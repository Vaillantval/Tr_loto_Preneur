"""Attribution et paiement des gains."""

from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from apps.accounting.services import fund_account
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings
from apps.core.uploads import validate_document
from apps.notifications.services import Text, htg, notify
from apps.wallet.models import LedgerAccount, LedgerEntry
from apps.wallet.services import Line, credit_prize, post_entry, system_account

from .models import Prize, PrizeCheque

CENT = Decimal("0.01")


def _ensure_provision(amount: Decimal, reference: str):
    """Gain garanti : si la provision ne suffit pas, l'opérateur complète l'écart."""
    provision = system_account(LedgerAccount.PRIZE_PROVISION)
    shortfall = amount - provision.balance()
    if shortfall > 0:
        post_entry(
            LedgerEntry.Kind.FUND_TOPUP,
            reference,
            [
                Line(system_account(LedgerAccount.OPERATOR_CONTRIBUTIONS), debit=shortfall),
                Line(provision, credit=shortfall),
            ],
            description="Complément de la provision pour gains garantis",
        )


@transaction.atomic
def award_pool(draw, pool, winning_tickets, total: Decimal, *, credit: bool):
    """Partage `total` à parts égales entre les billets gagnants (ordre du tirage).

    Le reste d'arrondi va au Fonds du département. En ligne (`credit=True`) les gains sont
    crédités immédiatement ; pour un tirage physique ils restent « déclarés » (chèque)."""
    if not winning_tickets or total <= 0:
        return []
    count = len(winning_tickets)
    share = (total / count).quantize(CENT, rounding=ROUND_DOWN)
    remainder = total - share * count
    _ensure_provision(total, f"TOPUP-PRIZE-{draw.public_id}-{pool.key}")
    department = pool.department.code if pool.department_id else None
    if remainder > 0:
        post_entry(
            LedgerEntry.Kind.ALLOCATION,
            f"PRZ-REM-{draw.public_id}-{pool.key}",
            [
                Line(system_account(LedgerAccount.PRIZE_PROVISION), debit=remainder),
                Line(fund_account(department), credit=remainder),
            ],
            description="Reste d'arrondi des gains versé au Fonds",
        )
    deadline = timezone.now() + timedelta(days=PlatformSettings.load().prize_claim_days)
    awarded = []
    for rank, ticket in enumerate(winning_tickets, start=1):
        prize = Prize.objects.create(
            ticket=ticket,
            draw=draw,
            pool=pool,
            user=ticket.user,
            rank=rank,
            amount=share,
            claim_deadline=deadline,
        )
        if credit:
            prize.ledger_entry = credit_prize(
                ticket.user, share, f"PRZ-{ticket.code}", metadata={"draw": str(draw.public_id)}
            )
            prize.status = Prize.Status.CREDITED
            prize.settled_at = timezone.now()
            prize.save(update_fields=["ledger_entry", "status", "settled_at"])
            claim = Text(gettext_noop("Le gain est déjà dans votre LotoWallet."))
        else:
            claim = Text(
                gettext_noop(
                    "Un chèque sera établi à votre nom : à retirer avant le %(date)s "
                    "avec votre pièce d'identité."
                ),
                date=f"{timezone.localtime(deadline):%d/%m/%Y}",
            )
        notify(
            "prize.won",
            ticket.user,
            {"amount": htg(share), "draw": draw.name, "ticket": ticket.code, "claim": claim},
            data={"route": f"/draws/{draw.public_id}/results", "draw": str(draw.public_id)},
        )
        awarded.append(prize)
    return awarded


# --- Chèques (tirages physiques) ---------------------------------------------------------------


def issue_cheque(prize: Prize, user, *, bank: str, cheque_number: str) -> PrizeCheque:
    """Émission du chèque : la provision devient une dette « chèques à payer »."""
    if not bank.strip() or not cheque_number.strip():
        raise BusinessError("cheque_incomplete", _("Banque et numéro de chèque obligatoires."))
    with transaction.atomic():
        prize = Prize.objects.select_for_update().get(pk=prize.pk)
        if prize.status != Prize.Status.DECLARED:
            raise BusinessError(
                "prize_not_declared",
                _("Seul un gain déclaré, non encore payé, peut recevoir un chèque."),
            )
        entry = post_entry(
            LedgerEntry.Kind.PRIZE_CHEQUE,
            f"CHQ-ISSUE-{prize.ticket.code}",
            [
                Line(system_account(LedgerAccount.PRIZE_PROVISION), debit=prize.amount),
                Line(system_account(LedgerAccount.CHEQUES_PAYABLE), credit=prize.amount),
            ],
            description=f"Chèque {bank} n° {cheque_number}",
            created_by=user,
        )
        try:
            with transaction.atomic():
                cheque = PrizeCheque.objects.create(
                    prize=prize,
                    bank=bank.strip(),
                    cheque_number=cheque_number.strip(),
                    amount=prize.amount,
                    issued_at=timezone.now(),
                    issued_by=user,
                    issue_entry=entry,
                )
        except IntegrityError as exc:
            raise BusinessError(
                "cheque_number_used", _("Ce numéro de chèque est déjà utilisé.")
            ) from exc
        prize.status = Prize.Status.CHEQUE_ISSUED
        prize.save(update_fields=["status"])
        notify(
            "prize.cheque_ready",
            prize.user,
            {"amount": htg(cheque.amount), "bank": cheque.bank},
            data={"route": "/tickets"},
        )
    record(
        "prize.cheque_issued",
        obj=prize,
        actor=user,
        after={"bank": cheque.bank, "number": cheque.cheque_number, "amount": str(cheque.amount)},
    )
    return cheque


def hand_over_cheque(
    cheque: PrizeCheque, user, *, id_type: str, id_number: str, proof=None
) -> PrizeCheque:
    """Remise du chèque au gagnant, après vérification de sa pièce d'identité en personne."""
    if proof:
        try:
            validate_document(proof)
        except DjangoValidationError as exc:
            raise BusinessError("invalid_file", exc.messages[0]) from exc
    if id_type not in dict(PrizeCheque.ID_TYPES) or len(id_number.strip()) < 4:
        raise BusinessError(
            "id_required", _("La pièce d'identité présentée par le gagnant est obligatoire.")
        )
    with transaction.atomic():
        cheque = PrizeCheque.objects.select_for_update().get(pk=cheque.pk)
        if cheque.status != PrizeCheque.Status.ISSUED:
            raise BusinessError("cheque_not_issued", _("Ce chèque n'est plus à remettre."))
        cheque.settle_entry = post_entry(
            LedgerEntry.Kind.PRIZE_CHEQUE,
            f"CHQ-PAID-{cheque.prize.ticket.code}",
            [
                Line(system_account(LedgerAccount.CHEQUES_PAYABLE), debit=cheque.amount),
                Line(system_account(LedgerAccount.BANK), credit=cheque.amount),
            ],
            description=f"Chèque {cheque.bank} n° {cheque.cheque_number} remis",
            created_by=user,
        )
        cheque.status = PrizeCheque.Status.HANDED_OVER
        cheque.handed_over_at = timezone.now()
        cheque.handed_by = user
        cheque.id_type = id_type
        cheque.id_number_last4 = id_number.strip()[-4:]
        if proof:
            cheque.proof.save(f"{cheque.prize.ticket.code}.{_ext(proof)}", proof, save=False)
        cheque.save()
        Prize.objects.filter(pk=cheque.prize_id).update(
            status=Prize.Status.PAID, settled_at=cheque.handed_over_at
        )
    record(
        "prize.cheque_handed_over",
        obj=cheque.prize,
        actor=user,
        after={"id_type": id_type, "id_last4": cheque.id_number_last4},
    )
    return cheque


def _ext(file) -> str:
    name = getattr(file, "name", "") or ""
    return name.rsplit(".", 1)[-1].lower() if "." in name else "bin"


def expire_unclaimed(now=None) -> int:
    """Gains non réclamés après le délai (tirages physiques) : versés au Fonds du département.
    Un chèque émis mais jamais remis est annulé."""
    now = now or timezone.now()
    count = 0
    candidates = Prize.objects.filter(
        status__in=[Prize.Status.DECLARED, Prize.Status.CHEQUE_ISSUED], claim_deadline__lt=now
    )
    for prize in candidates.select_related("pool__department", "ticket"):
        with transaction.atomic():
            prize = Prize.objects.select_for_update().get(pk=prize.pk)
            if prize.status not in {Prize.Status.DECLARED, Prize.Status.CHEQUE_ISSUED}:
                continue
            department = prize.pool.department.code if prize.pool.department_id else None
            source = LedgerAccount.PRIZE_PROVISION
            if prize.status == Prize.Status.CHEQUE_ISSUED:
                source = LedgerAccount.CHEQUES_PAYABLE
                PrizeCheque.objects.filter(prize=prize).update(status=PrizeCheque.Status.VOID)
            prize.ledger_entry = post_entry(
                LedgerEntry.Kind.PRIZE_EXPIRY,
                f"PRZ-EXP-{prize.ticket.code}",
                [
                    Line(system_account(source), debit=prize.amount),
                    Line(fund_account(department), credit=prize.amount),
                ],
                description="Gain non réclamé versé au Fonds",
            )
            prize.status = Prize.Status.EXPIRED
            prize.settled_at = now
            prize.save(update_fields=["ledger_entry", "status", "settled_at"])
            count += 1
    return count
