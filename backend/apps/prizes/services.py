"""Attribution et paiement des gains."""

from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from django.db import transaction
from django.utils import timezone

from apps.accounting.services import fund_account
from apps.core.models import PlatformSettings
from apps.wallet.models import LedgerAccount, LedgerEntry
from apps.wallet.services import Line, credit_prize, post_entry, system_account

from .models import Prize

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
        awarded.append(prize)
    return awarded


def expire_unclaimed(now=None) -> int:
    """Gains non réclamés (tirages physiques) après le délai : versés au Fonds du département."""
    now = now or timezone.now()
    count = 0
    for prize in Prize.objects.filter(
        status=Prize.Status.DECLARED, claim_deadline__lt=now
    ).select_related("pool__department"):
        with transaction.atomic():
            prize = Prize.objects.select_for_update().get(pk=prize.pk)
            if prize.status != Prize.Status.DECLARED:
                continue
            department = prize.pool.department.code if prize.pool.department_id else None
            prize.ledger_entry = post_entry(
                LedgerEntry.Kind.PRIZE_EXPIRY,
                f"PRZ-EXP-{prize.ticket.code}",
                [
                    Line(system_account(LedgerAccount.PRIZE_PROVISION), debit=prize.amount),
                    Line(fund_account(department), credit=prize.amount),
                ],
                description="Gain non réclamé versé au Fonds",
            )
            prize.status = Prize.Status.EXPIRED
            prize.settled_at = now
            prize.save(update_fields=["ledger_entry", "status", "settled_at"])
            count += 1
    return count
