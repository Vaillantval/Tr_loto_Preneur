"""Ventilation des ventes entre prix, Fonds (par département), taxes, exploitation et réserve."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.wallet.models import LedgerAccount, LedgerEntry
from apps.wallet.services import Line, post_entry, system_account

from .models import RevenueSplitRule, SaleAllocation

CENT = Decimal("0.01")
HUNDRED = Decimal("100")
NATIONAL = "national"


def fund_account(department_code: str | None) -> LedgerAccount:
    """Sous-compte du Fonds LotoPreneur par département (ou national)."""
    code = (department_code or NATIONAL).lower()
    account, _created = LedgerAccount.objects.get_or_create(
        code=f"fund:{code}",
        defaults={
            "name": f"Fonds LotoPreneur — {department_code or 'national'}",
            "kind": LedgerAccount.Kind.LIABILITY,
        },
    )
    return account


def split_amount(amount: Decimal, rule: RevenueSplitRule, prize_pct: Decimal | None = None):
    """Répartit un montant. Si `prize_pct` est imposé (gain en pourcentage des ventes), le
    reste est réparti entre les autres postes au prorata de la règle. Le reste d'arrondi va à
    la réserve, pour que la somme soit exactement égale au montant."""
    others = {
        "fund": rule.fund_pct,
        "taxes": rule.taxes_pct,
        "operations": rule.operations_pct,
        "reserve": rule.reserve_pct,
    }
    if prize_pct is None:
        prize_pct = rule.prize_pct
        weights = others
    else:
        base = sum(others.values())
        remaining = HUNDRED - prize_pct
        weights = {k: (v / base * remaining if base else Decimal("0")) for k, v in others.items()}
    shares = {"prize": (amount * prize_pct / HUNDRED).quantize(CENT, ROUND_HALF_UP)}
    for key, pct in weights.items():
        shares[key] = (amount * pct / HUNDRED).quantize(CENT, ROUND_HALF_UP)
    shares["reserve"] += amount - sum(shares.values())
    return shares


@transaction.atomic
def allocate_order(order, *, prize_pct: Decimal | None = None) -> SaleAllocation:
    """Ventile une commande payée (débit du compte des ventes)."""
    existing = SaleAllocation.objects.filter(order=order).first()
    if existing:
        return existing
    rule = RevenueSplitRule.current()
    shares = split_amount(order.amount, rule, prize_pct)
    department = (
        order.pool.department.code
        if order.pool.department_id
        else (order.user.department.code if order.user.department_id else None)
    )
    targets = {
        "prize": system_account(LedgerAccount.PRIZE_PROVISION),
        "fund": fund_account(department),
        "taxes": system_account(LedgerAccount.TAXES),
        "operations": system_account(LedgerAccount.OPERATIONS),
        "reserve": system_account(LedgerAccount.RESERVE),
    }
    lines = [Line(system_account(LedgerAccount.DRAW_SALES), debit=order.amount)] + [
        Line(targets[key], credit=value) for key, value in shares.items() if value > 0
    ]
    entry = post_entry(
        LedgerEntry.Kind.ALLOCATION,
        f"{order.reference}-ALLOC",
        lines,
        description="Ventilation de la vente",
        metadata={"order": order.reference, "rule": rule.pk},
    )
    return SaleAllocation.objects.create(
        order=order,
        rule=rule,
        amount=order.amount,
        entry=entry,
        breakdown={k: str(v) for k, v in shares.items()} | {"fund_account": targets["fund"].code},
    )


@transaction.atomic
def reverse_allocation(allocation: SaleAllocation) -> SaleAllocation:
    """Annule une ventilation (remboursement) : les montants reviennent au compte des ventes."""
    if allocation.reversal_entry_id:
        return allocation
    lines = [
        Line(line.account, debit=line.credit)
        for line in allocation.entry.lines.all()
        if line.credit > 0
    ]
    lines.append(Line(system_account(LedgerAccount.DRAW_SALES), credit=allocation.amount))
    entry = post_entry(
        LedgerEntry.Kind.ALLOCATION,
        f"{allocation.order.reference}-ALLOC-REV",
        lines,
        description="Annulation de la ventilation",
        metadata={"order": allocation.order.reference},
    )
    allocation.reversal_entry = entry
    allocation.save(update_fields=["reversal_entry"])
    return allocation
