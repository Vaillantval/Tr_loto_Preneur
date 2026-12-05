"""Les candidats du Fonds sont tenus informés (lot 7)."""

import pytest

from apps.audit.approvals import approve
from apps.fund import services
from apps.notifications.models import Notification
from apps.payments import services as payments

pytestmark = pytest.mark.django_db


def events(user):
    return list(
        Notification.objects.filter(user=user, channel="in_app")
        .order_by("id")
        .values_list("event", flat=True)
    )


def test_application_lifecycle_notifications(scored, admins, fund_money, send_now):
    applicant = scored.applicant
    assert events(applicant) == ["fund.application_submitted"]
    submitted = Notification.objects.get(
        user=applicant, event="fund.application_submitted", channel="in_app"
    )
    assert "éligible" in submitted.body
    approve(
        services.propose_selection(scored, admins[0], amount="100000", tranches=["100000"]),
        admins[1],
    )
    selected = Notification.objects.get(
        user=applicant, event="fund.application_selected", channel="in_app"
    )
    assert "100 000 HTG" in selected.body
    fund_money()
    tranche = scored.disbursements.get()
    approve(services.request_disbursement(tranche, admins[0], method="moncash"), admins[1])
    payments.process_next_withdrawal()
    paid = Notification.objects.get(
        user=applicant, event="fund.disbursement_paid", channel="in_app"
    )
    assert "tranche 1" in paid.body.lower()
    assert any(m["to"] == applicant.phone_number for m in send_now["sms"])


def test_ineligible_and_rejected(make_application, admins, send_now):
    application = make_application(description="court")
    note = Notification.objects.get(event="fund.application_submitted", channel="in_app")
    assert "conditions" in note.body
    services.reject_application(application, admins[0], "Inéligible")
    assert events(application.applicant)[-1] == "fund.application_rejected"
