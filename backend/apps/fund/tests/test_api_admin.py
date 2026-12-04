from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import Approval
from apps.fund import services
from apps.fund.models import Application, Disbursement, Story

from .conftest import pdf_file

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def client_for(applicant):
    client = APIClient()
    client.force_authenticate(applicant)
    return client


def test_public_calls_and_stories(call, api_client):
    data = api_client.get("/api/v1/fund/calls/", HTTP_ACCEPT_LANGUAGE="fr").json()
    assert [c["id"] for c in data] == [str(call.public_id)]
    assert data[0]["is_open"] and len(data[0]["criteria"]) == 5
    assert "Âge minimum" in data[0]["conditions"]
    detail = api_client.get(f"/api/v1/fund/calls/{call.public_id}/").json()
    assert detail["description_html"].startswith("<p>")
    assert api_client.get("/api/v1/fund/stories/").json() == []


def test_application_api_flow(call, client_for, applicant):
    created = client_for.post(
        "/api/v1/fund/applications/",
        {
            "call": str(call.public_id),
            "project_name": "Atelier couture",
            "sector": "crafts",
            "amount_requested": "50000",
        },
        format="json",
    )
    assert created.status_code == 201, created.json()
    app_id = created.json()["id"]
    assert created.json()["department"] == "OUE" and created.json()["status"] == "draft"
    patched = client_for.patch(
        f"/api/v1/fund/applications/{app_id}/",
        {"description": "y" * 300, "budget_total": "90000", "use_of_funds": "Machines"},
        format="json",
    )
    assert patched.status_code == 200
    upload = client_for.post(
        f"/api/v1/fund/applications/{app_id}/documents/",
        {"kind": "business_plan", "file": pdf_file()},
        format="multipart",
    )
    assert upload.status_code == 201
    submitted = client_for.post(f"/api/v1/fund/applications/{app_id}/submit/").json()
    assert submitted["status"] == "eligible" and submitted["eligibility_report"] == []
    assert len(client_for.get("/api/v1/fund/applications/").json()) == 1
    again = client_for.post(f"/api/v1/fund/applications/{app_id}/submit/")
    assert again.status_code == 400 and again.json()["code"] == "already_submitted"
    report = client_for.post(
        f"/api/v1/fund/applications/{app_id}/reports/", {"text": "Démarrage"}, format="json"
    )
    assert report.status_code == 400 and report.json()["code"] == "not_funded"


def test_ineligible_report_is_shown_to_the_applicant(call, client_for):
    app_id = client_for.post(
        "/api/v1/fund/applications/",
        {
            "call": str(call.public_id),
            "project_name": "X",
            "sector": "tech",
            "amount_requested": "999999",
        },
        format="json",
    ).json()["id"]
    data = client_for.post(
        f"/api/v1/fund/applications/{app_id}/submit/", HTTP_ACCEPT_LANGUAGE="ht"
    ).json()
    assert data["status"] == "ineligible"
    assert {f["rule"] for f in data["eligibility_report"]} == {"max_amount", "minimum_file"}


def test_other_players_cannot_see_an_application(make_application, auth_client):
    application = make_application()
    url = f"/api/v1/fund/applications/{application.public_id}/"
    assert auth_client.get(url).status_code == 404
    assert auth_client.post(f"{url}submit/").status_code == 404


def test_document_size_limit(make_application, client_for):
    application = make_application(submit=False)
    big = SimpleUploadedFile("big.pdf", b"0" * (10 * 1024 * 1024 + 1))
    response = client_for.post(
        f"/api/v1/fund/applications/{application.public_id}/documents/",
        {"kind": "photo", "file": big},
        format="multipart",
    )
    assert response.status_code == 400


def test_beneficiary_report_via_api(make_application, client_for):
    application = make_application()
    Application.objects.filter(pk=application.pk).update(status=Application.Status.FUNDED)
    response = client_for.post(
        f"/api/v1/fund/applications/{application.public_id}/reports/",
        {"text": "Ventes en hausse", "jobs_created": 2, "revenue": "30000"},
        format="json",
    )
    assert response.status_code == 201


def test_published_story_in_api_and_web(make_application, admins, api_client, client):
    application = make_application()
    story = Story.objects.create(
        application=application,
        title="Couture",
        body="**Bravo**",
        consent_file=SimpleUploadedFile("c.pdf", b"%PDF"),
        consent_date=timezone.localdate(),
    )
    services.publish_story(story, admins[0])
    data = api_client.get("/api/v1/fund/stories/").json()
    assert data[0]["department"] == "OUE" and "<strong>Bravo</strong>" in data[0]["body_html"]
    assert client.get(reverse("fund:story", args=[story.public_id])).status_code == 200
    page = client.get(reverse("fund:home")).content.decode()
    assert "Couture" in page and "Appel 2027" in page
    assert client.get(reverse("fund:call", args=[application.call.public_id])).status_code == 200


# --- Back-office ---------------------------------------------------------------------------------


@pytest.fixture
def staff_client(client, admins):
    for user in admins:
        user.is_superuser = True
        user.save()
    client.force_login(admins[0])
    return client


def test_admin_scoring_selection_and_disbursement(
    make_application, staff_client, admins, grid, client
):
    application = make_application()
    change = staff_client.get(reverse("admin:fund_application_change", args=[application.pk]))
    assert reverse("admin:fund_application_score", args=[application.pk]) in change.content.decode()

    url = reverse("admin:fund_application_score", args=[application.pk])
    assert staff_client.get(url).status_code == 200
    incomplete = staff_client.post(url, {f"c{c.pk}": 7 for c in grid.criteria.all()[:2]})
    assert "Notez chaque critère" in incomplete.content.decode()
    staff_client.post(url, {f"c{c.pk}": 7 for c in grid.criteria.all()})
    application.refresh_from_db()
    assert application.total_score == D("70.00")

    ranking = staff_client.get(
        reverse("admin:fund_application_ranking", args=[application.call_id])
    )
    assert application.project_name in ranking.content.decode()

    select = reverse("admin:fund_application_select", args=[application.pk])
    staff_client.post(select, {"amount": "100000", "tranches": "50000, 50000", "reason": "Top"})
    approval = Approval.objects.get(action="fund.select")
    client.force_login(admins[1])
    client.post(
        reverse("admin:audit_approval_changelist"),
        {"action": "approve_selected", "_selected_action": [approval.pk]},
    )
    application.refresh_from_db()
    assert application.status == Application.Status.SELECTED

    tranche = application.disbursements.first()
    request_url = reverse("admin:fund_disbursement_request", args=[tranche.pk])
    assert client.get(request_url).status_code == 200
    client.post(request_url, {"method": "moncash", "recipient": "", "justification": ""})
    tranche.refresh_from_db()
    assert tranche.status == Disbursement.Status.PENDING


def test_admin_conflict_review_reject_and_follow_up(make_application, staff_client, admins):
    application = make_application()
    score_url = reverse("admin:fund_application_score", args=[application.pk])
    staff_client.post(score_url, {"has_conflict": "on"})
    assert application.declarations.get().has_conflict

    review = reverse("admin:fund_application_review", args=[application.pk])
    staff_client.post(review, {"eligible": "0", "reason": "Pièce falsifiée"})
    application.refresh_from_db()
    assert application.status == Application.Status.INELIGIBLE
    blocked = staff_client.post(review, {"eligible": "1", "reason": "x"})
    assert blocked.status_code == 302

    reject_url = reverse("admin:fund_application_reject", args=[application.pk])
    staff_client.post(reject_url, {"reason": "Inéligible"})
    application.refresh_from_db()
    assert application.status == Application.Status.REJECTED
    page = staff_client.get(reverse("admin:fund_application_change", args=[application.pk]))
    assert page.status_code == 200

    follow = reverse("admin:fund_application_follow_up", args=[application.pk])
    error = staff_client.post(follow, {"kind": "visit", "text": "Visite"})
    assert "après le premier versement" in error.content.decode()
    Application.objects.filter(pk=application.pk).update(status=Application.Status.FUNDED)
    staff_client.post(follow, {"kind": "visit", "text": "Visite", "jobs_created": "2"})
    assert application.follow_ups.count() == 1


def test_admin_call_publication_and_story_actions(staff_client, grid, call, make_application):
    from apps.fund.models import FundCall

    add = staff_client.post(
        reverse("admin:fund_fundcall_add"),
        {
            "title_fr": "Appel Sud",
            "description_fr": "Pour le Sud",
            "opens_at_0": "2027-01-01",
            "opens_at_1": "08:00",
            "closes_at_0": "2027-02-01",
            "closes_at_1": "08:00",
            "envelope": "100000",
            "max_amount_per_project": "50000",
            "sectors": "[]",
            "required_documents": "[]",
            "grid": grid.pk,
            "rules-TOTAL_FORMS": "0",
            "rules-INITIAL_FORMS": "0",
        },
    )
    assert add.status_code == 302
    new = FundCall.objects.get(title_fr="Appel Sud")
    assert new.rules.count() == 8 and not new.is_published
    staff_client.post(
        reverse("admin:fund_fundcall_changelist"),
        {"action": "publish", "_selected_action": [new.pk]},
    )
    new.refresh_from_db()
    assert new.is_published
    assert staff_client.get(reverse("admin:fund_fundcall_changelist")).status_code == 200

    story = Story.objects.create(title="Sans consentement", body="x")
    staff_client.post(
        reverse("admin:fund_story_changelist"),
        {"action": "publish", "_selected_action": [story.pk]},
    )
    story.refresh_from_db()
    assert not story.is_published
    Story.objects.filter(pk=story.pk).update(is_published=True)
    staff_client.post(
        reverse("admin:fund_story_changelist"),
        {"action": "unpublish", "_selected_action": [story.pk]},
    )
    story.refresh_from_db()
    assert not story.is_published
