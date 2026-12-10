"""Opérations du LotoWallet. Point d'entrée unique pour tout mouvement d'argent.

Chaque fonction publique est atomique et idempotente : rejouer une opération avec la même
référence renvoie l'écriture existante sans rien reposter.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings

from .models import ZERO, LedgerAccount, LedgerEntry, LedgerLine, Wallet

CENT = Decimal("0.01")


class LedgerError(BusinessError):
    default_code = "ledger_error"

    def __init__(self, message, code=None, status=None):
        super().__init__(code or self.default_code, message, status)


class UnbalancedEntry(LedgerError):
    default_code = "unbalanced_entry"


class InsufficientFunds(LedgerError):
    default_code = "insufficient_funds"

    def __init__(self, message=None):
        super().__init__(message or _("Solde insuffisant."))


class ReferenceConflict(LedgerError):
    """Une référence déjà utilisée pour une autre opération."""

    default_code = "reference_conflict"
    status = 409


@dataclass(frozen=True)
class Line:
    account: LedgerAccount
    debit: Decimal = ZERO
    credit: Decimal = ZERO


def money(value) -> Decimal:
    """Convertit en Decimal à deux décimales ; refuse les float."""
    if isinstance(value, float):
        raise TypeError("Les montants doivent être des Decimal, jamais des float.")
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def system_account(code: str) -> LedgerAccount:
    return LedgerAccount.objects.get(code=code)


def post_entry(kind, reference, lines, *, description="", metadata=None, created_by=None):
    """Poste une écriture équilibrée, ou renvoie l'existante si la référence est connue.

    Verrouille les comptes concernés (ordre croissant d'id, pour éviter les interblocages) et
    refuse toute écriture qui rendrait négatif un compte qui ne l'autorise pas.
    """
    lines = [Line(line.account, money(line.debit), money(line.credit)) for line in lines]
    if not lines:
        raise UnbalancedEntry("Une écriture doit contenir au moins une ligne.")
    for line in lines:
        if (line.debit > 0) == (line.credit > 0) or line.debit < 0 or line.credit < 0:
            raise UnbalancedEntry("Chaque ligne doit avoir un débit ou un crédit positif.")
    if sum(line.debit for line in lines) != sum(line.credit for line in lines):
        raise UnbalancedEntry("Écriture déséquilibrée : débits ≠ crédits.")

    existing = LedgerEntry.objects.filter(reference=reference).first()
    if existing is not None:
        return _check_replay(existing, kind)

    try:
        with transaction.atomic():
            account_ids = sorted({line.account.pk for line in lines})
            accounts = {
                a.pk: a
                for a in LedgerAccount.objects.select_for_update()
                .filter(pk__in=account_ids)
                .order_by("pk")
            }
            entry = LedgerEntry.objects.create(
                reference=reference,
                kind=kind,
                description=description[:255],
                metadata=metadata or {},
                created_by=created_by,
                checksum=LedgerEntry.compute_checksum(
                    reference, [(ln.account.pk, ln.debit, ln.credit) for ln in lines]
                ),
            )
            LedgerLine.objects.bulk_create(
                LedgerLine(entry=entry, account_id=ln.account.pk, debit=ln.debit, credit=ln.credit)
                for ln in lines
            )
            for account in accounts.values():
                if not account.allow_negative and account.balance() < 0:
                    raise InsufficientFunds()
            return entry
    except IntegrityError:
        # Course sur la même référence : l'autre transaction a gagné.
        existing = LedgerEntry.objects.filter(reference=reference).first()
        if existing is None:
            raise
        return _check_replay(existing, kind)


def _check_replay(entry, kind):
    if entry.kind != kind:
        raise ReferenceConflict(f"Référence {entry.reference} déjà utilisée ({entry.kind}).")
    return entry


# --- Wallet --------------------------------------------------------------------------------


def get_or_create_wallet(user) -> Wallet:
    wallet = (
        Wallet.objects.filter(user=user).select_related("available", "winnings", "locked").first()
    )
    if wallet:
        return wallet
    with transaction.atomic():
        base = f"user:{user.public_id}"

        def account(suffix, name):
            return LedgerAccount.objects.create(
                code=f"{base}:{suffix}",
                name=f"{name} — {user.phone_number}",
                kind=LedgerAccount.Kind.LIABILITY,
                owner=user,
                allow_negative=False,
            )

        try:
            with transaction.atomic():
                return Wallet.objects.create(
                    user=user,
                    available=account("available", "Dépôts"),
                    winnings=account("winnings", "Gains"),
                    locked=account("locked", "Bloqué"),
                )
        except IntegrityError:
            return Wallet.objects.get(user=user)


@dataclass(frozen=True)
class Balances:
    available: Decimal
    winnings: Decimal
    locked: Decimal
    withdrawable: Decimal

    @property
    def spendable(self) -> Decimal:
        return self.available + self.winnings

    @property
    def total(self) -> Decimal:
        return self.available + self.winnings + self.locked


def balances(user) -> Balances:
    wallet = get_or_create_wallet(user)
    available = wallet.available.balance()
    winnings = wallet.winnings.balance()
    locked = wallet.locked.balance()
    deposit_withdrawable = PlatformSettings.load().deposit_withdrawable
    withdrawable = winnings + (available if deposit_withdrawable else ZERO)
    return Balances(available, winnings, locked, withdrawable)


def _split(amount, first: tuple[LedgerAccount, Decimal], second: tuple[LedgerAccount, Decimal]):
    """Répartit un montant entre deux sources (la première d'abord)."""
    take_first = min(amount, max(first[1], ZERO))
    take_second = amount - take_first
    if take_second > max(second[1], ZERO):
        raise InsufficientFunds()
    return [
        (acc, part) for acc, part in ((first[0], take_first), (second[0], take_second)) if part > 0
    ]


def credit_deposit(user, amount, reference, **kwargs):
    """Dépôt PlopPlop confirmé : le solde marchand augmente, le joueur est crédité."""
    amount = money(amount)
    wallet = get_or_create_wallet(user)
    return post_entry(
        LedgerEntry.Kind.DEPOSIT,
        reference,
        [
            Line(system_account(LedgerAccount.PLOPPLOP_BALANCE), debit=amount),
            Line(wallet.available, credit=amount),
        ],
        description=kwargs.pop("description", "Dépôt"),
        **kwargs,
    )


def debit_purchase(user, amount, reference, *, to_account=None, **kwargs):
    """Achat payé depuis le wallet : dépôts d'abord, puis gains."""
    amount = money(amount)
    if amount <= 0:
        raise LedgerError("Montant invalide.")
    existing = LedgerEntry.objects.filter(reference=reference).first()
    if existing:
        return _check_replay(existing, LedgerEntry.Kind.PURCHASE)
    target = to_account or system_account(LedgerAccount.DRAW_SALES)
    with transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(user=user)
        parts = _split(
            amount,
            (wallet.available, wallet.available.balance()),
            (wallet.winnings, wallet.winnings.balance()),
        )
        lines = [Line(acc, debit=part) for acc, part in parts] + [Line(target, credit=amount)]
        return post_entry(
            LedgerEntry.Kind.PURCHASE,
            reference,
            lines,
            description=kwargs.pop("description", "Achat de billets"),
            **kwargs,
        )


def lock_for_withdrawal(user, amount, reference, **kwargs):
    """Bloque montant + frais : gains d'abord, puis dépôts si ceux-ci sont retirables."""
    amount = money(amount)
    if amount <= 0:
        raise LedgerError("Montant invalide.")
    existing = LedgerEntry.objects.filter(reference=reference).first()
    if existing:
        return _check_replay(existing, LedgerEntry.Kind.WITHDRAWAL_LOCK)
    with transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(user=user)
        deposits = wallet.available.balance()
        if not PlatformSettings.load().deposit_withdrawable:
            deposits = ZERO
        parts = _split(
            amount, (wallet.winnings, wallet.winnings.balance()), (wallet.available, deposits)
        )
        lines = [Line(acc, debit=part) for acc, part in parts] + [
            Line(wallet.locked, credit=amount)
        ]
        metadata = {
            **kwargs.pop("metadata", {}),
            "sources": {acc.code: str(part) for acc, part in parts},
        }
        return post_entry(
            LedgerEntry.Kind.WITHDRAWAL_LOCK,
            reference,
            lines,
            description=kwargs.pop("description", "Blocage pour retrait"),
            metadata=metadata,
            **kwargs,
        )


def release_lock(lock_entry: LedgerEntry, reference, **kwargs):
    """Retrait échoué : les montants bloqués retournent à leurs comptes d'origine."""
    sources = lock_entry.metadata.get("sources", {})
    locked_line = lock_entry.lines.select_related("account").get(credit__gt=0)
    lines = [Line(locked_line.account, debit=locked_line.credit)] + [
        Line(LedgerAccount.objects.get(code=code), credit=Decimal(value))
        for code, value in sources.items()
    ]
    return post_entry(
        LedgerEntry.Kind.WITHDRAWAL_RELEASE,
        reference,
        lines,
        description=kwargs.pop("description", "Déblocage (retrait échoué)"),
        metadata={"lock_reference": lock_entry.reference},
        **kwargs,
    )


def settle_withdrawal(lock_entry: LedgerEntry, actual_total, reference, **kwargs):
    """Retrait réussi : sortie du solde marchand pour le total réel (montant + frais réels).

    Si les frais réels sont inférieurs à l'estimation, l'écart revient au joueur ; s'ils sont
    supérieurs, l'opérateur l'absorbe (compte d'exploitation).
    """
    actual_total = money(actual_total)
    locked_line = lock_entry.lines.select_related("account").get(credit__gt=0)
    locked_amount = locked_line.credit
    wallet = Wallet.objects.filter(locked=locked_line.account).select_related("available").first()
    if wallet is not None:
        refund_account = wallet.available
    else:  # blocage hors wallet joueur (ex. décaissement du Fonds) : retour à la source
        source_code = next(iter(lock_entry.metadata.get("sources", {})))
        refund_account = LedgerAccount.objects.get(code=source_code)
    lines = [
        Line(locked_line.account, debit=locked_amount),
        Line(system_account(LedgerAccount.PLOPPLOP_BALANCE), credit=actual_total),
    ]
    difference = locked_amount - actual_total
    if difference > 0:
        lines.append(Line(refund_account, credit=difference))
    elif difference < 0:
        lines.append(Line(system_account(LedgerAccount.OPERATIONS), debit=-difference))
    return post_entry(
        LedgerEntry.Kind.WITHDRAWAL_SETTLE,
        reference,
        lines,
        description=kwargs.pop("description", "Retrait effectué"),
        metadata={"lock_reference": lock_entry.reference, "actual_total": str(actual_total)},
        **kwargs,
    )


def lock_account_for_payout(source: LedgerAccount, amount, reference, **kwargs):
    """Bloque un montant d'un compte système (ex. sous-compte du Fonds) pour un retrait
    PlopPlop ; s'utilise ensuite avec `release_lock` / `settle_withdrawal`."""
    amount = money(amount)
    if amount <= 0:
        raise LedgerError("Montant invalide.")
    if source.balance() < amount:
        raise InsufficientFunds()
    metadata = {**kwargs.pop("metadata", {}), "sources": {source.code: str(amount)}}
    return post_entry(
        LedgerEntry.Kind.WITHDRAWAL_LOCK,
        reference,
        [
            Line(source, debit=amount),
            Line(system_account(LedgerAccount.PAYOUTS_LOCKED), credit=amount),
        ],
        description=kwargs.pop("description", "Blocage pour décaissement"),
        metadata=metadata,
        **kwargs,
    )


def credit_prize(user, amount, reference, **kwargs):
    """Gain en ligne : de la provision prix vers les gains (retirables) du joueur."""
    amount = money(amount)
    wallet = get_or_create_wallet(user)
    return post_entry(
        LedgerEntry.Kind.PRIZE,
        reference,
        [
            Line(system_account(LedgerAccount.PRIZE_PROVISION), debit=amount),
            Line(wallet.winnings, credit=amount),
        ],
        description=kwargs.pop("description", "Gain"),
        **kwargs,
    )


def refund(user, amount, reference, *, from_account=None, **kwargs):
    """Remboursement (annulation de tirage, achat tardif) vers les dépôts du joueur."""
    amount = money(amount)
    wallet = get_or_create_wallet(user)
    source = from_account or system_account(LedgerAccount.DRAW_SALES)
    return post_entry(
        LedgerEntry.Kind.REFUND,
        reference,
        [Line(source, debit=amount), Line(wallet.available, credit=amount)],
        description=kwargs.pop("description", "Remboursement"),
        **kwargs,
    )


# --- Contrôles -------------------------------------------------------------------------------


def check_ledger() -> list[str]:
    """Vérifie l'intégrité du registre. Retourne la liste des anomalies (vide si tout va bien)."""
    problems = []
    totals = LedgerLine.objects.aggregate(d=Sum("debit"), c=Sum("credit"))
    if (totals["d"] or ZERO) != (totals["c"] or ZERO):
        problems.append(f"Registre global déséquilibré : D={totals['d']} C={totals['c']}")

    for entry in LedgerEntry.objects.prefetch_related("lines").iterator(chunk_size=500):
        lines = list(entry.lines.all())
        debit = sum((ln.debit for ln in lines), ZERO)
        credit = sum((ln.credit for ln in lines), ZERO)
        if debit != credit:
            problems.append(f"Écriture {entry.reference} déséquilibrée (D={debit} C={credit})")
        checksum = LedgerEntry.compute_checksum(
            entry.reference, [(ln.account_id, ln.debit, ln.credit) for ln in lines]
        )
        if checksum != entry.checksum:
            problems.append(f"Écriture {entry.reference} modifiée (empreinte invalide)")

    for account in (
        LedgerAccount.objects.filter(allow_negative=False).filter(Q(lines__isnull=False)).distinct()
    ):
        if account.balance() < 0:
            problems.append(f"Compte {account.code} négatif ({account.balance()})")
    return problems
