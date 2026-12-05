"""Dépôts et retraits PlopPlop.

Principes :
- un dépôt n'est crédité qu'après confirmation par l'API PlopPlop (`paiement-verify`), jamais
  sur la seule foi d'une URL de retour ou d'un webhook ;
- chaque opération a une référence unique (DEP-…, WD-…) qui rend le crédit idempotent ;
- les retraits sont envoyés un par un, avec au moins WITHDRAWAL_COOLDOWN_SECONDS entre deux
  envois (limite PlopPlop de 120 s par IP).
"""

import json
import logging
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.phone import normalize_phone
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings
from apps.kyc.services import can_withdraw
from apps.notifications.services import htg, notify
from apps.wallet import services as wallet

from .gateway import GatewayError, get_gateway, verify_webhook_signature
from .models import (
    Deposit,
    PaymentWebhookEvent,
    Withdrawal,
    WithdrawalAttempt,
    WithdrawalFeeRule,
)

logger = logging.getLogger(__name__)

REFRESH_INTERVAL_SECONDS = 10
QUEUE_LOCK_KEY = "payments:withdrawal-queue-lock"
LOW_BALANCE_KEY = "payments:merchant-balance-low"


def _new_reference(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:20].upper()}"


# ============================================================================================
# Dépôts
# ============================================================================================


def create_deposit(user, amount, method, *, request=None) -> Deposit:
    platform = PlatformSettings.load()
    amount = wallet.money(amount)
    if user.is_self_excluded:
        raise BusinessError("self_excluded", _("Votre compte est en auto-exclusion."), 403)
    allowed = platform.active_payment_methods
    if method != Deposit.Method.ALL and method not in allowed:
        raise BusinessError("method_unavailable", _("Ce moyen de paiement n'est pas disponible."))
    if not platform.deposit_min <= amount <= platform.deposit_max:
        raise BusinessError(
            "amount_out_of_range",
            _("Le montant doit être compris entre %(min)s et %(max)s HTG.")
            % {"min": platform.deposit_min, "max": platform.deposit_max},
        )

    gateway = get_gateway()
    deposit = Deposit.objects.create(
        user=user,
        amount=amount,
        method=method,
        reference=_new_reference("DEP"),
        gateway=gateway.name,
    )
    try:
        created = gateway.create_payment(deposit.reference, amount, method, request=request)
    except GatewayError as exc:
        deposit.status = Deposit.Status.FAILED
        deposit.failure_reason = str(exc)[:255]
        deposit.save(update_fields=["status", "failure_reason", "updated_at"])
        raise BusinessError(
            "payment_unavailable", _("Le service de paiement est momentanément indisponible."), 502
        ) from exc
    deposit.transaction_id = created.transaction_id
    deposit.payment_url = created.url or ""
    deposit.status = Deposit.Status.PENDING
    deposit.save(update_fields=["transaction_id", "payment_url", "status", "updated_at"])
    return deposit


def confirm_deposit(deposit: Deposit) -> Deposit:
    """Interroge PlopPlop et crédite le wallet si le paiement est confirmé (idempotent)."""
    if deposit.is_final:
        return deposit
    try:
        status = get_gateway().verify_payment(deposit.reference)
    except GatewayError as exc:
        logger.warning("Vérification du dépôt %s impossible : %s", deposit.reference, exc)
        return deposit

    with transaction.atomic():
        deposit = Deposit.objects.select_for_update().get(pk=deposit.pk)
        if deposit.is_final:
            return deposit
        deposit.last_checked_at = timezone.now()
        fields = ["last_checked_at", "updated_at"]
        if status.paid:
            if status.amount is not None and status.amount != deposit.amount:
                deposit.status = Deposit.Status.ANOMALY
                deposit.failure_reason = (
                    f"Montant confirmé {status.amount} ≠ montant attendu {deposit.amount}"
                )
                fields += ["status", "failure_reason"]
                record(
                    "deposit.amount_mismatch",
                    obj=deposit,
                    after={"confirmed": str(status.amount), "expected": str(deposit.amount)},
                )
            else:
                entry = wallet.credit_deposit(
                    deposit.user,
                    deposit.amount,
                    deposit.reference,
                    metadata={"deposit": str(deposit.public_id), "method": status.method},
                )
                deposit.ledger_entry = entry
                deposit.status = Deposit.Status.CONFIRMED
                deposit.confirmed_at = timezone.now()
                deposit.provider_reference = status.provider_reference
                fields += ["ledger_entry", "status", "confirmed_at", "provider_reference"]
                notify(
                    "deposit.confirmed",
                    deposit.user,
                    {"amount": htg(deposit.amount)},
                    data={"route": "/wallet"},
                )
        deposit.save(update_fields=fields)
    if deposit.status == Deposit.Status.CONFIRMED and deposit.order_id:
        from apps.draws.services import on_deposit_confirmed

        on_deposit_confirmed(deposit)
    return deposit


def refresh_deposit(deposit: Deposit) -> Deposit:
    """Vérification à la demande (écran d'attente), au plus une fois toutes les 10 s."""
    if deposit.is_final:
        return deposit
    recent = (
        deposit.last_checked_at
        and (timezone.now() - deposit.last_checked_at).total_seconds() < REFRESH_INTERVAL_SECONDS
    )
    if recent:
        return deposit
    return confirm_deposit(deposit)


def reconcile_deposits() -> dict:
    """Rattrape les dépôts en attente (les webhooks ne sont pas garantis) et expire les vieux."""
    now = timezone.now()
    expired = Deposit.objects.filter(
        status__in=[Deposit.Status.PENDING, Deposit.Status.CREATED],
        created_at__lt=now - timedelta(hours=settings.DEPOSIT_EXPIRY_HOURS),
    )
    checked = confirmed = 0
    for deposit in expired:
        deposit = confirm_deposit(deposit)  # dernière chance avant expiration
        if deposit.status == Deposit.Status.PENDING:
            Deposit.objects.filter(pk=deposit.pk, status=Deposit.Status.PENDING).update(
                status=Deposit.Status.EXPIRED, updated_at=now
            )
    for deposit in Deposit.objects.filter(
        status=Deposit.Status.PENDING, created_at__lt=now - timedelta(minutes=1)
    ):
        checked += 1
        if confirm_deposit(deposit).status == Deposit.Status.CONFIRMED:
            confirmed += 1
    return {"checked": checked, "confirmed": confirmed}


# --- Webhooks ---------------------------------------------------------------------------------


def receive_webhook(body: bytes, signature: str) -> PaymentWebhookEvent:
    """Enregistre la notification brute ; le traitement se fait ensuite en tâche de fond."""
    valid = verify_webhook_signature(body, signature)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {}
    transaction_data = payload.get("transaction") or {}
    event = PaymentWebhookEvent.objects.create(
        event=str(payload.get("event", ""))[:50],
        reference=str(transaction_data.get("reference_id", ""))[:50],
        body=body.decode("utf-8", errors="replace"),
        signature=signature[:100],
        signature_valid=valid,
        status=(
            PaymentWebhookEvent.Status.RECEIVED if valid else PaymentWebhookEvent.Status.REJECTED
        ),
    )
    if valid:
        from .tasks import process_webhook_event

        transaction.on_commit(lambda: process_webhook_event.delay(event.pk))
    return event


def process_webhook(event_id: int) -> PaymentWebhookEvent:
    event = PaymentWebhookEvent.objects.get(pk=event_id)
    if event.status != PaymentWebhookEvent.Status.RECEIVED:
        return event
    deposit = Deposit.objects.filter(reference=event.reference).first()
    if deposit is None or event.event not in {"transaction.status_changed", "transaction.created"}:
        event.status = PaymentWebhookEvent.Status.IGNORED
    else:
        try:
            confirm_deposit(deposit)  # revérifie toujours auprès de l'API
            event.status = PaymentWebhookEvent.Status.PROCESSED
        except Exception as exc:  # noqa: BLE001 — on garde la trace, la réconciliation repassera
            logger.exception("Webhook %s en erreur", event.pk)
            event.status = PaymentWebhookEvent.Status.ERROR
            event.error = str(exc)[:2000]
    event.processed_at = timezone.now()
    event.save(update_fields=["status", "error", "processed_at"])
    return event


# ============================================================================================
# Retraits
# ============================================================================================


def estimate_fee(amount, method) -> Decimal:
    rule = WithdrawalFeeRule.objects.filter(method=method).first()
    return rule.estimate(wallet.money(amount)) if rule else Decimal("0.00")


def quote_withdrawal(amount, method) -> dict:
    amount = wallet.money(amount)
    fee = estimate_fee(amount, method)
    return {"amount": amount, "fee": fee, "total": amount + fee}


def _withdrawn_today(user) -> Decimal:
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    total = (
        Withdrawal.objects.filter(user=user, created_at__gte=start, purpose="player")
        .exclude(status__in=[Withdrawal.Status.FAILED, Withdrawal.Status.CANCELLED])
        .aggregate(s=Sum("amount"))["s"]
    )
    return total or Decimal("0.00")


def request_withdrawal(user, amount, method, recipient) -> Withdrawal:
    platform = PlatformSettings.load()
    amount = wallet.money(amount)
    if method not in PlatformSettings.WITHDRAWAL_METHODS or (
        method not in platform.active_payment_methods
    ):
        raise BusinessError("method_unavailable", _("Ce moyen de retrait n'est pas disponible."))
    try:
        recipient = normalize_phone(recipient)
    except Exception as exc:
        raise BusinessError(
            "invalid_recipient", _("Numéro de téléphone haïtien invalide (format 509XXXXXXXX).")
        ) from exc
    if not platform.withdrawal_min <= amount <= platform.withdrawal_max:
        raise BusinessError(
            "amount_out_of_range",
            _("Le montant doit être compris entre %(min)s et %(max)s HTG.")
            % {"min": platform.withdrawal_min, "max": platform.withdrawal_max},
        )
    if _withdrawn_today(user) + amount > platform.withdrawal_daily_max:
        raise BusinessError("daily_limit_reached", _("Plafond de retrait journalier atteint."))
    if not can_withdraw(user):
        raise BusinessError(
            "kyc_required", _("Une vérification d'identité est nécessaire pour retirer."), 403
        )

    fee = estimate_fee(amount, method)
    reference = _new_reference("WD")
    with transaction.atomic():
        lock = wallet.lock_for_withdrawal(
            user, amount + fee, f"{reference}-LOCK", metadata={"withdrawal": reference}
        )
        withdrawal = Withdrawal.objects.create(
            user=user,
            amount=amount,
            estimated_fee=fee,
            method=method,
            recipient=recipient,
            reference=reference,
            lock_entry=lock,
        )
    from .tasks import withdrawal_queue_tick

    transaction.on_commit(lambda: withdrawal_queue_tick.delay())
    if recipient != user.phone_number:
        record(
            "withdrawal.other_recipient",
            obj=withdrawal,
            actor=user,
            after={"recipient": recipient[:5] + "••••" + recipient[-2:]},
        )
    return withdrawal


def create_payout_withdrawal(
    source_account, beneficiary, amount, method, recipient, *, reference_prefix="FD", metadata=None
) -> Withdrawal:
    """Retrait PlopPlop financé par un compte système (décaissement du Fonds).

    Les frais estimés sont ajoutés au montant bloqué sur le compte source ; les contrôles
    réservés aux joueurs (plafonds, KYC) ne s'appliquent pas, la décision ayant été validée
    par deux administrateurs."""
    amount = wallet.money(amount)
    if method not in PlatformSettings.WITHDRAWAL_METHODS:
        raise BusinessError("method_unavailable", _("Ce moyen de retrait n'est pas disponible."))
    try:
        recipient = normalize_phone(recipient)
    except Exception as exc:
        raise BusinessError(
            "invalid_recipient", _("Numéro de téléphone haïtien invalide (format 509XXXXXXXX).")
        ) from exc
    fee = estimate_fee(amount, method)
    reference = _new_reference(reference_prefix)
    with transaction.atomic():
        lock = wallet.lock_account_for_payout(
            source_account,
            amount + fee,
            f"{reference}-LOCK",
            metadata={"withdrawal": reference, **(metadata or {})},
        )
        withdrawal = Withdrawal.objects.create(
            user=beneficiary,
            amount=amount,
            estimated_fee=fee,
            method=method,
            recipient=recipient,
            reference=reference,
            lock_entry=lock,
            purpose="fund",
        )
    from .tasks import withdrawal_queue_tick

    transaction.on_commit(lambda: withdrawal_queue_tick.delay())
    return withdrawal


def queue_position(withdrawal: Withdrawal) -> int | None:
    if withdrawal.status != Withdrawal.Status.QUEUED:
        return None
    return Withdrawal.objects.filter(
        status=Withdrawal.Status.QUEUED, created_at__lte=withdrawal.created_at
    ).count()


def _log_attempt(withdrawal, outcome, *, error_code="", message="", response=None):
    WithdrawalAttempt.objects.create(
        withdrawal=withdrawal,
        outcome=outcome,
        error_code=error_code,
        message=message[:2000],
        response=response,
    )


def _complete_success(withdrawal: Withdrawal, total, transaction_id=""):
    with transaction.atomic():
        withdrawal = Withdrawal.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status in Withdrawal.FINAL:
            return withdrawal
        total = wallet.money(total) if total is not None else withdrawal.total_locked
        entry = wallet.settle_withdrawal(
            withdrawal.lock_entry, total, f"{withdrawal.reference}-SETTLE"
        )
        withdrawal.settle_entry = entry
        withdrawal.actual_fee = total - withdrawal.amount
        withdrawal.status = Withdrawal.Status.SUCCEEDED
        withdrawal.transaction_id = transaction_id or withdrawal.transaction_id
        withdrawal.completed_at = timezone.now()
        withdrawal.save()
        _notify_purpose(withdrawal)
        if withdrawal.purpose == "player":
            notify(
                "withdrawal.succeeded",
                withdrawal.user,
                {"amount": htg(withdrawal.amount), "recipient": _masked(withdrawal.recipient)},
                data={"route": "/wallet/history?tab=withdrawals"},
            )
    return withdrawal


def _masked(phone: str) -> str:
    return f"••••{phone[-4:]}" if phone else ""


def _notify_purpose(withdrawal: Withdrawal):
    """Les décaissements du Fonds suivent l'issue de leur retrait PlopPlop."""
    if withdrawal.purpose == "fund":
        from apps.fund.services import on_payout_completed

        on_payout_completed(withdrawal)


def _complete_failure(withdrawal: Withdrawal, reason: str, *, actor=None):
    with transaction.atomic():
        withdrawal = Withdrawal.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status in Withdrawal.FINAL:
            return withdrawal
        wallet.release_lock(withdrawal.lock_entry, f"{withdrawal.reference}-RELEASE")
        withdrawal.status = Withdrawal.Status.FAILED
        withdrawal.failure_reason = reason[:255]
        withdrawal.completed_at = timezone.now()
        withdrawal.save()
        _notify_purpose(withdrawal)
        _notify_failure(withdrawal)
    if actor is not None:
        record("withdrawal.marked_failed", obj=withdrawal, actor=actor, reason=reason)
    return withdrawal


def _notify_failure(withdrawal: Withdrawal):
    if withdrawal.purpose == "player":
        notify(
            "withdrawal.failed",
            withdrawal.user,
            {"amount": htg(withdrawal.amount), "reason": withdrawal.failure_reason},
            data={"route": "/wallet/history?tab=withdrawals"},
        )


def _cooldown_remaining() -> float:
    last = (
        WithdrawalAttempt.objects.order_by("-created_at")
        .values_list("created_at", flat=True)
        .first()
    )
    if last is None:
        return 0.0
    elapsed = (timezone.now() - last).total_seconds()
    return max(0.0, settings.WITHDRAWAL_COOLDOWN_SECONDS - elapsed)


def process_next_withdrawal() -> Withdrawal | None:
    """Envoie le plus ancien retrait en file, si le délai entre deux envois est respecté."""
    if _cooldown_remaining() > 0 or cache.get(LOW_BALANCE_KEY):
        return None
    with transaction.atomic():
        withdrawal = (
            Withdrawal.objects.select_for_update(skip_locked=True)
            .filter(status=Withdrawal.Status.QUEUED)
            .order_by("created_at")
            .first()
        )
        if withdrawal is None:
            return None
        withdrawal.status = Withdrawal.Status.SENDING
        withdrawal.attempts += 1
        withdrawal.sent_at = timezone.now()
        withdrawal.save(update_fields=["status", "attempts", "sent_at", "updated_at"])
    return send_withdrawal(withdrawal)


def send_withdrawal(withdrawal: Withdrawal) -> Withdrawal:
    gateway = get_gateway()
    try:
        result = gateway.withdraw(
            amount=withdrawal.amount,
            method=withdrawal.method,
            recipient=withdrawal.recipient,
            reference=withdrawal.reference,
        )
    except GatewayError as exc:
        if exc.uncertain:
            # Délai dépassé à l'étape d'exécution : on ne sait pas si l'argent est parti.
            _log_attempt(withdrawal, "uncertain", error_code=exc.code, message=str(exc))
            Withdrawal.objects.filter(pk=withdrawal.pk).update(status=Withdrawal.Status.SENT)
            return Withdrawal.objects.get(pk=withdrawal.pk)
        _log_attempt(withdrawal, "error", error_code=exc.code, message=str(exc))
        return _requeue_or_fail(withdrawal, str(exc))

    _log_attempt(
        withdrawal,
        result.status,
        error_code=result.error_code,
        message=result.message,
        response=result.raw,
    )
    if result.status == "success":
        return _complete_success(withdrawal, result.total, result.transaction_id)
    if result.status == "pending":
        Withdrawal.objects.filter(pk=withdrawal.pk).update(
            status=Withdrawal.Status.SENT, transaction_id=result.transaction_id
        )
        return Withdrawal.objects.get(pk=withdrawal.pk)
    if result.status == "failed":
        return _complete_failure(withdrawal, result.message or result.error_code)

    code = result.error_code
    if code == "DUPLICATE_REFERENCE":
        Withdrawal.objects.filter(pk=withdrawal.pk).update(status=Withdrawal.Status.SENT)
        return verify_withdrawal(Withdrawal.objects.get(pk=withdrawal.pk))
    if code == "INSUFFICIENT_BALANCE":
        cache.set(LOW_BALANCE_KEY, True, timeout=3600)
        record(
            "payments.merchant_balance_low",
            obj=withdrawal,
            after={"pending_withdrawal": str(withdrawal.amount)},
        )
        logger.error("Solde marchand PlopPlop insuffisant : file de retraits suspendue.")
        return _requeue(withdrawal, count_attempt=False)
    if code == "WITHDRAWAL_COOLDOWN":
        return _requeue(withdrawal, count_attempt=False)
    return _requeue_or_fail(withdrawal, result.message or code or "Erreur inconnue")


def _requeue(withdrawal, *, count_attempt=True):
    updates = {"status": Withdrawal.Status.QUEUED}
    if not count_attempt:
        updates["attempts"] = max(0, withdrawal.attempts - 1)
    Withdrawal.objects.filter(pk=withdrawal.pk).update(**updates)
    return Withdrawal.objects.get(pk=withdrawal.pk)


def _requeue_or_fail(withdrawal, reason):
    if withdrawal.attempts >= settings.WITHDRAWAL_MAX_ATTEMPTS:
        return _complete_failure(withdrawal, reason)
    return _requeue(withdrawal)


def verify_withdrawal(withdrawal: Withdrawal) -> Withdrawal:
    """Interroge PlopPlop pour un retrait envoyé dont l'issue n'est pas connue."""
    try:
        result = get_gateway().verify_withdrawal(withdrawal.reference)
    except GatewayError as exc:
        logger.warning("Vérification du retrait %s impossible : %s", withdrawal.reference, exc)
        return withdrawal
    if result.status == "success":
        return _complete_success(withdrawal, result.total, result.transaction_id)
    if result.status in {"failed", "refunded"}:
        return _complete_failure(withdrawal, f"PlopPlop : {result.status}")
    if result.status == "not_found" and withdrawal.status == Withdrawal.Status.SENT:
        # Jamais arrivé chez PlopPlop : on peut le renvoyer sans risque de double paiement.
        return _requeue(withdrawal, count_attempt=False)
    return withdrawal


def verify_sent_withdrawals() -> int:
    count = 0
    for withdrawal in Withdrawal.objects.filter(status=Withdrawal.Status.SENT):
        verify_withdrawal(withdrawal)
        count += 1
    # Envoi interrompu (worker arrêté pendant l'envoi) : traité comme incertain
    stale = timezone.now() - timedelta(minutes=10)
    Withdrawal.objects.filter(status=Withdrawal.Status.SENDING, sent_at__lt=stale).update(
        status=Withdrawal.Status.SENT
    )
    return count


def cancel_withdrawal(withdrawal: Withdrawal, actor, reason: str) -> Withdrawal:
    """Annulation par un admin d'un retrait encore en file : les fonds sont débloqués."""
    with transaction.atomic():
        withdrawal = Withdrawal.objects.select_for_update().get(pk=withdrawal.pk)
        if withdrawal.status != Withdrawal.Status.QUEUED:
            raise BusinessError(
                "not_cancellable", _("Seul un retrait en file d'attente peut être annulé.")
            )
        wallet.release_lock(withdrawal.lock_entry, f"{withdrawal.reference}-RELEASE")
        withdrawal.status = Withdrawal.Status.CANCELLED
        withdrawal.failure_reason = reason[:255]
        withdrawal.completed_at = timezone.now()
        withdrawal.save()
        _notify_purpose(withdrawal)
        _notify_failure(withdrawal)
    record("withdrawal.cancelled", obj=withdrawal, actor=actor, reason=reason)
    return withdrawal


def check_merchant_balance() -> Decimal | None:
    """Compare le solde marchand aux retraits en attente ; suspend la file s'il manque."""
    try:
        balance = get_gateway().balance()
    except GatewayError as exc:
        logger.warning("Solde marchand indisponible : %s", exc)
        return None
    pending = Withdrawal.objects.filter(
        status__in=[Withdrawal.Status.QUEUED, Withdrawal.Status.SENDING]
    ).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    cache.set("payments:merchant-balance", str(balance), timeout=2 * 3600)
    if balance < pending * Decimal("1.05"):
        cache.set(LOW_BALANCE_KEY, True, timeout=3600)
        record(
            "payments.merchant_balance_low",
            after={"balance": str(balance), "pending": str(pending)},
        )
        from apps.ops.alerts import raise_alert

        raise_alert(
            "merchant_balance_low",
            "Solde marchand PlopPlop insuffisant",
            f"Solde disponible {balance} HTG pour {pending} HTG de retraits en file : "
            "la file des retraits est suspendue jusqu'au réapprovisionnement.",
            context={"balance": str(balance), "pending": str(pending)},
        )
    else:
        cache.delete(LOW_BALANCE_KEY)
    return balance
