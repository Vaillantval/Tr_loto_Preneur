from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from apps.accounting import services, tasks
from apps.accounting.models import FundTopUp
from apps.accounting.services import fund_account
from apps.audit.approvals import approve, reject
from apps.audit.models import Approval
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings
from apps.sponsors.models import Sponsor
from apps.sponsors.services import record_contribution
from apps.wallet.models import LedgerAccount
from apps.wallet.services import check_ledger

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def admins(django_user_model):
    users = []
    for phone in ("50937700001", "50937700002"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True, is_superuser=True)
        user.groups.add(Group.objects.get(name="admin"))
        users.append(user)
    return users


@pytest.fixture
def minimum():
    settings = PlatformSettings.load()
    settings.fund_monthly_minimum = D("10000")
    settings.save()
    return settings.fund_monthly_minimum


@pytest.fixture
def sponsor(db):
    return Sponsor.objects.create(name="Banque Lakay", level="gold")


def this_month():
    return timezone.localdate().replace(day=1)


def test_proposals_only_for_departments_under_the_minimum(minimum, sponsor, admins):
    record_contribution(
        sponsor,
        admins[0],
        amount="4000",
        received_at=date.today(),
        bank_reference="VIR-1",
        department=_dep("OUE"),
    )
    record_contribution(
        sponsor,
        admins[0],
        amount="12000",
        received_at=date.today(),
        bank_reference="VIR-2",
        department=_dep("NRD"),
    )
    created = services.propose_topups(this_month())
    by_code = {t.department.code: t for t in created}
    assert "NRD" not in by_code and len(created) == 9
    assert (by_code["OUE"].received, by_code["OUE"].amount) == (D("4000.00"), D("6000.00"))
    assert services.propose_topups(this_month()) == []  # idempotent


def _dep(code):
    from apps.core.models import Department

    return Department.objects.get(code=code)


def test_operator_topup_needs_two_admins(minimum, admins):
    topup = services.propose_topups(this_month())[0]
    approval = services.request_topup(topup, admins[0], source="operator")
    with pytest.raises(BusinessError):
        services.request_topup(topup, admins[0], source="operator")
    with pytest.raises(BusinessError):
        approve(approval, admins[0])
    approve(approval, admins[1])
    topup.refresh_from_db()
    assert topup.status == FundTopUp.Status.EXECUTED
    assert fund_account(topup.department.code).balance() == D("10000")
    assert LedgerAccount.objects.get(code="operator_contributions").balance() == D("-10000")
    assert check_ledger() == []


def test_sponsor_topup_debits_the_bank(minimum, admins, sponsor):
    topup = services.propose_topups(this_month())[0]
    with pytest.raises(BusinessError) as exc:
        services.request_topup(topup, admins[0], source="sponsor")
    assert exc.value.code == "invalid_source"
    approve(services.request_topup(topup, admins[0], source="sponsor", sponsor=sponsor), admins[1])
    topup.refresh_from_db()
    assert topup.sponsor == sponsor and topup.entry is not None
    assert LedgerAccount.objects.get(code="bank").balance() == D("10000")


def test_rejected_topup_can_be_requested_again_or_waived(minimum, admins):
    topup = services.propose_topups(this_month())[0]
    reject(services.request_topup(topup, admins[0], source="operator"), admins[1], "Plus tard")
    topup.refresh_from_db()
    assert topup.status == FundTopUp.Status.PROPOSED
    with pytest.raises(BusinessError):
        services.waive_topup(topup, admins[0], " ")
    services.waive_topup(topup, admins[0], "Fonds déjà suffisant")
    topup.refresh_from_db()
    assert topup.status == FundTopUp.Status.WAIVED
    with pytest.raises(BusinessError):
        services.waive_topup(topup, admins[0], "encore")


def test_monthly_task_targets_previous_month(minimum, monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda: date(2027, 3, 15))
    assert tasks.propose_monthly_topups() == 0  # seulement le 1er du mois
    monkeypatch.setattr(timezone, "localdate", lambda: date(2027, 3, 1))
    assert tasks.propose_monthly_topups() == 10
    assert set(FundTopUp.objects.values_list("month", flat=True)) == {date(2027, 2, 1)}


def test_admin_decide_view(minimum, admins, client, sponsor):
    topup = services.propose_topups(this_month())[0]
    client.force_login(admins[0])
    listing = client.get(reverse("admin:accounting_fundtopup_changelist")).content.decode()
    url = reverse("admin:accounting_fundtopup_decide", args=[topup.pk])
    assert url in listing
    assert client.get(url).status_code == 200
    error = client.post(url, {"source": "operator", "reason": "", "waive": "1"})
    assert "Un motif est obligatoire" in error.content.decode()
    client.post(url, {"source": "sponsor", "sponsor": sponsor.pk, "reason": "Convention"})
    topup.refresh_from_db()
    assert topup.status == FundTopUp.Status.PENDING
    assert Approval.objects.filter(action="fund.topup").count() == 1
    other = FundTopUp.objects.exclude(pk=topup.pk).first()
    client.post(
        reverse("admin:accounting_fundtopup_decide", args=[other.pk]),
        {"source": "operator", "reason": "Rien à faire", "waive": "1"},
    )
    other.refresh_from_db()
    assert other.status == FundTopUp.Status.WAIVED
