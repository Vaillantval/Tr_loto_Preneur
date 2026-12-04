import json
from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.impact import services, tasks
from apps.impact.models import ImpactSnapshot, TransparencyReport
from apps.sponsors.models import Sponsor
from apps.sponsors.services import record_contribution

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def activity(make_player, django_user_model):
    """Un peu d'activité : contribution d'un sponsor au Fonds de l'Ouest."""
    from apps.core.models import Department

    staff = django_user_model.objects.create_superuser("50937500001", "Motdepasse!2026")
    player = make_player(first_name="Wilda", last_name="Jeanty")
    record_contribution(
        Sponsor.objects.create(name="S"),
        staff,
        amount="7500",
        received_at=date.today(),
        bank_reference="V1",
        department=Department.objects.get(code="OUE"),
    )
    return player


def test_snapshot_aggregates_without_personal_data(activity):
    snapshot = services.compute_snapshot()
    data = snapshot.data
    west = next(d for d in data["departments"] if d["code"] == "OUE")
    assert west["fund_collected"] == "7500.00" and data["fund_collected"] == "7500.00"
    assert len(data["departments"]) == 10
    dump = json.dumps(data)
    for personal in (activity.phone_number, "Wilda", "Jeanty", str(activity.public_id)):
        assert personal not in dump


def test_api_and_public_page(activity, api_client, client):
    data = api_client.get("/api/v1/impact/").json()
    assert ImpactSnapshot.objects.count() == 1  # calculé à la demande si absent
    assert data["fund_collected"] == "7500.00" and data["transparency_reports"] == []
    page = client.get(reverse("impact:impact")).content.decode()
    assert "7500.00" in page


def test_monthly_transparency_report(activity, api_client):
    month = timezone.localdate()
    report = services.build_monthly_report(month)
    assert report.month == month.replace(day=1)
    assert report.pdf.read().startswith(b"%PDF")
    assert report.data["allocation"]["fund"] == "0"
    again = services.build_monthly_report(month)  # régénération idempotente
    assert TransparencyReport.objects.count() == 1 and again.pk == report.pk
    listed = api_client.get("/api/v1/impact/").json()["transparency_reports"]
    assert listed[0]["month"] == f"{month:%Y-%m}"


def test_nightly_task_builds_report_on_the_first(activity, monkeypatch):
    tasks.compute_snapshot()
    assert TransparencyReport.objects.count() == (1 if timezone.localdate().day == 1 else 0)
    monkeypatch.setattr(timezone, "localdate", lambda: date(2027, 3, 1))
    tasks.compute_snapshot()
    assert TransparencyReport.objects.filter(month=date(2027, 2, 1)).exists()
