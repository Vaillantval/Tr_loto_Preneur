from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounting.services import fund_account
from apps.core.exceptions import BusinessError
from apps.core.models import Department
from apps.fund.models import Application, ProjectFollowUp
from apps.sponsors import services
from apps.sponsors.models import Sponsor, SponsorContribution
from apps.wallet.models import LedgerAccount
from apps.wallet.services import check_ledger

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def sponsor(db):
    return Sponsor.objects.create(
        name="Digicel Foundation", level="platinum", website="https://example.org"
    )


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_superuser("50937600001", "Motdepasse!2026")


def test_contribution_feeds_the_fund_from_the_bank(sponsor, staff):
    west = Department.objects.get(code="OUE")
    services.record_contribution(
        sponsor,
        staff,
        amount="25000",
        received_at=date.today(),
        bank_reference="CHQ-778",
        department=west,
    )
    services.record_contribution(
        sponsor, staff, amount="5000", received_at=date.today(), bank_reference="VIR-9"
    )
    assert fund_account("OUE").balance() == D("25000")
    assert fund_account(None).balance() == D("5000")
    assert LedgerAccount.objects.get(code="bank").balance() == D("30000")
    assert services.total_contributed(sponsor) == D("30000")
    assert check_ledger() == []
    for kwargs in ({"amount": "0", "bank_reference": "X"}, {"amount": "10", "bank_reference": " "}):
        with pytest.raises(BusinessError):
            services.record_contribution(sponsor, staff, received_at=date.today(), **kwargs)


def test_admin_records_contribution_through_the_service(sponsor, staff, client):
    client.force_login(staff)
    response = client.post(
        reverse("admin:sponsors_sponsorcontribution_add"),
        {
            "sponsor": sponsor.pk,
            "amount": "15000",
            "department": "",
            "fund_call": "",
            "received_at": "2026-12-01",
            "bank_reference": "VIR-12",
            "note": "",
        },
    )
    assert response.status_code == 302
    contribution = SponsorContribution.objects.get()
    assert contribution.entry and contribution.recorded_by == staff
    assert fund_account(None).balance() == D("15000")
    invalid = client.post(
        reverse("admin:sponsors_sponsorcontribution_add"),
        {"sponsor": sponsor.pk, "amount": "-5", "received_at": "2026-12-01", "bank_reference": "X"},
    )
    assert invalid.status_code == 200 and SponsorContribution.objects.count() == 1
    assert client.get(reverse("admin:sponsors_sponsor_changelist")).status_code == 200
    detail = client.get(
        reverse("admin:sponsors_sponsorcontribution_change", args=[contribution.pk])
    )
    assert detail.status_code == 200


def test_partners_page_and_api(sponsor, client, api_client):
    Sponsor.objects.create(name="Petit partenaire", level="partner")
    Sponsor.objects.create(name="Caché", level="gold", is_public=False)
    data = api_client.get("/api/v1/sponsors/").json()
    assert [s["name"] for s in data] == ["Digicel Foundation", "Petit partenaire"]
    page = client.get(reverse("impact:partners")).content.decode()
    assert "Digicel Foundation" in page and "Caché" not in page


def test_sponsor_portal(sponsor, staff, make_player, client):
    user = make_player(password="Sponsor-pass-2026")
    login = reverse("sponsors:login")
    assert client.get(reverse("sponsors:portal")).url.startswith(login)
    client.force_login(user)
    assert client.get(reverse("sponsors:portal")).status_code == 404  # pas lié à un sponsor
    client.logout()
    sponsor.users.add(user)
    response = client.post(login, {"username": user.phone_number, "password": "Sponsor-pass-2026"})
    assert response.status_code == 302 and response.url == reverse("sponsors:portal")

    west = Department.objects.get(code="OUE")
    services.record_contribution(
        sponsor,
        staff,
        amount="25000",
        received_at=date.today(),
        bank_reference="CHQ-1",
        department=west,
    )
    from apps.fund.models import FundCall, ScoringGrid

    call = FundCall.objects.create(
        title="A",
        description="B",
        opens_at=timezone.now(),
        closes_at=timezone.now(),
        envelope=1,
        max_amount_per_project=1,
        grid=ScoringGrid.objects.first(),
    )
    project = Application.objects.create(
        call=call,
        applicant=user,
        department=west,
        project_name="Ferme avicole",
        sector="agriculture",
        status=Application.Status.FOLLOW_UP,
    )
    ProjectFollowUp.objects.create(
        application=project, kind="report", text="50 poules", jobs_created=2, author=user
    )
    page = client.get(reverse("sponsors:portal")).content.decode()
    assert "CHQ-1" in page and "Ferme avicole" in page and "50 poules" in page

    other = Sponsor.objects.create(name="Second")
    other.users.add(user)
    services.record_contribution(
        other, staff, amount="100", received_at=date.today(), bank_reference="NAT-1"
    )  # national : tous les projets
    page = client.get(reverse("sponsors:portal") + f"?s={other.public_id}").content.decode()
    assert "Ferme avicole" in page and "Second" in page
    client.post(reverse("sponsors:logout"))
    assert client.get(reverse("sponsors:portal")).status_code == 302
