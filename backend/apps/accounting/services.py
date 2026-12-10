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


# --- Minimum mensuel garanti du Fonds -------------------------------------------------------


def month_bounds(month):
    """(début, fin) du mois, en heure de Port-au-Prince."""
    from datetime import datetime

    from django.utils import timezone

    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime(month.year, month.month, 1), tz)
    end_year, end_month = (
        (month.year + 1, 1) if month.month == 12 else (month.year, month.month + 1)
    )
    return start, timezone.make_aware(datetime(end_year, end_month, 1), tz)


def received_in_month(account, month) -> Decimal:
    """Entrées du mois dans un sous-compte du Fonds (ventes nettes des annulations, gains
    expirés, restes d'arrondi, abondements, contributions)."""
    from django.db.models import Sum

    from apps.wallet.models import LedgerLine

    start, end = month_bounds(month)
    lines = LedgerLine.objects.filter(
        account=account, entry__created_at__gte=start, entry__created_at__lt=end
    )
    inflow = lines.aggregate(s=Sum("credit"))["s"] or Decimal("0")
    reversals = lines.filter(entry__kind=LedgerEntry.Kind.ALLOCATION).aggregate(s=Sum("debit"))[
        "s"
    ] or Decimal("0")
    return inflow - reversals


def propose_topups(month) -> list:
    """Crée les propositions d'abondement des départements sous le minimum (idempotent)."""
    from apps.core.models import Department, PlatformSettings

    from .models import FundTopUp

    month = month.replace(day=1)
    minimum = PlatformSettings.load().fund_monthly_minimum
    created = []
    for department in Department.objects.filter(is_active=True):
        received = received_in_month(fund_account(department.code), month)
        shortfall = (minimum - received).quantize(CENT)
        if shortfall <= 0 or FundTopUp.objects.filter(department=department, month=month).exists():
            continue
        created.append(
            FundTopUp.objects.create(
                department=department,
                month=month,
                minimum=minimum,
                received=received,
                amount=shortfall,
            )
        )
    return created


def request_topup(topup, user, *, source, sponsor=None, reason=""):
    from django.utils.translation import gettext_lazy as _

    from apps.audit.approvals import request_approval
    from apps.core.exceptions import BusinessError

    from .models import FundTopUp

    if topup.status != FundTopUp.Status.PROPOSED:
        raise BusinessError("topup_not_proposed", _("Cet abondement a déjà été traité."))
    if source not in FundTopUp.Source.values or (
        source == FundTopUp.Source.SPONSOR and sponsor is None
    ):
        raise BusinessError("invalid_source", _("Indiquez la source de l'abondement."))
    approval = request_approval(
        "fund.topup",
        topup,
        requested_by=user,
        reason=reason or str(_("Minimum mensuel garanti du Fonds")),
        payload={"source": source, "sponsor": sponsor.pk if sponsor else None},
    )
    topup.status = FundTopUp.Status.PENDING
    topup.source = source
    topup.sponsor = sponsor
    topup.approval = approval
    topup.save(update_fields=["status", "source", "sponsor", "approval"])
    return approval


def waive_topup(topup, user, reason: str):
    """Écarte un abondement proposé (ex. Fonds déjà suffisant) ; motif journalisé."""
    from django.utils.translation import gettext_lazy as _

    from apps.audit.services import record
    from apps.core.exceptions import BusinessError

    from .models import FundTopUp

    if topup.status != FundTopUp.Status.PROPOSED:
        raise BusinessError("topup_not_proposed", _("Cet abondement a déjà été traité."))
    if not reason.strip():
        raise BusinessError("reason_required", _("Un motif est obligatoire."))
    topup.status = FundTopUp.Status.WAIVED
    topup.save(update_fields=["status"])
    record("fund.topup_waived", obj=topup, actor=user, reason=reason)
    return topup


def _register_topup_handler():
    from apps.audit.approvals import register

    from .models import FundTopUp

    def _on_reject(approval, topup):
        FundTopUp.objects.filter(pk=topup.pk, status=FundTopUp.Status.PENDING).update(
            status=FundTopUp.Status.PROPOSED
        )

    @register("fund.topup", on_reject=_on_reject)
    def _execute(approval, topup):
        topup = FundTopUp.objects.select_for_update().get(pk=topup.pk)
        debit = (
            LedgerAccount.OPERATOR_CONTRIBUTIONS
            if topup.source == FundTopUp.Source.OPERATOR
            else LedgerAccount.BANK
        )
        topup.entry = post_entry(
            LedgerEntry.Kind.FUND_TOPUP,
            f"TOPUP-{topup.department.code}-{topup.month:%Y%m}",
            [
                Line(system_account(debit), debit=topup.amount),
                Line(fund_account(topup.department.code), credit=topup.amount),
            ],
            description=f"Abondement du Fonds {topup.department} {topup.month:%m/%Y}",
        )
        topup.status = FundTopUp.Status.EXECUTED
        topup.save(update_fields=["entry", "status"])


_register_topup_handler()
