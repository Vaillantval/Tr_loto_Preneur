import uuid
from decimal import Decimal

from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.accounting.services import fund_account
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.wallet.models import LedgerAccount, LedgerEntry
from apps.wallet.services import Line, money, post_entry, system_account

from .models import SponsorContribution


@transaction.atomic
def record_contribution(
    sponsor, user, *, amount, received_at, bank_reference, department=None, fund_call=None, note=""
) -> SponsorContribution:
    """Enregistre un versement reçu : compte bancaire → Fonds (département ou national)."""
    amount = money(amount)
    if amount <= 0:
        raise BusinessError("invalid_amount", _("Montant invalide."))
    if not bank_reference.strip():
        raise BusinessError("reference_required", _("La référence bancaire est obligatoire."))
    target = fund_account(department.code if department else None)
    entry = post_entry(
        LedgerEntry.Kind.FUND_TOPUP,
        f"SPONSOR-{uuid.uuid4().hex[:16].upper()}",
        [Line(system_account(LedgerAccount.BANK), debit=amount), Line(target, credit=amount)],
        description=f"Contribution {sponsor} ({bank_reference})",
        created_by=user,
        metadata={"sponsor": str(sponsor.public_id)},
    )
    contribution = SponsorContribution.objects.create(
        sponsor=sponsor,
        amount=amount,
        department=department,
        fund_call=fund_call,
        received_at=received_at,
        bank_reference=bank_reference.strip(),
        note=note,
        entry=entry,
        recorded_by=user,
    )
    record(
        "sponsor.contribution_recorded",
        obj=contribution,
        actor=user,
        after={"amount": str(amount), "fund": target.code},
    )
    return contribution


def total_contributed(sponsor) -> Decimal:
    from django.db.models import Sum

    return sponsor.contributions.aggregate(s=Sum("amount"))["s"] or Decimal("0")
