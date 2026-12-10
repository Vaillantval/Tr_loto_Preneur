from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audit.approvals import approve, reject
from apps.audit.models import Approval
from apps.core.exceptions import BusinessError
from apps.core.models import Department
from apps.fund import services
from apps.fund.models import (
    Application,
    Disbursement,
    EligibilityRule,
    ExcludedPerson,
    ProjectFollowUp,
    Story,
)
from apps.payments import services as payments
from apps.payments.models import Withdrawal, WithdrawalAttempt
from apps.wallet.models import LedgerAccount
from apps.wallet.services import check_ledger

from .conftest import FILLED, adult_birthdate, pdf_file

pytestmark = pytest.mark.django_db
D = Decimal


def failed_rules(application):
    return [f["rule"] for f in application.eligibility_report]


# --- Appels et éligibilité ----


def test_publish_creates_one_rule_per_condition(call):
    assert call.is_open
    assert set(call.rules.values_list("kind", flat=True)) == set(EligibilityRule.Kind.values)


def test_publish_requires_valid_dates_and_grid(make_call, grid, admins):
    with pytest.raises(BusinessError) as exc:
        make_call(closes_at=timezone.now() - timedelta(days=2))
    assert exc.value.code == "invalid_dates"
    grid.criteria.all().delete()
    with pytest.raises(BusinessError) as exc:
        make_call()
    assert exc.value.code == "grid_empty"


def test_complete_application_is_eligible(make_application):
    application = make_application()
    assert application.status == Application.Status.ELIGIBLE
    assert application.eligibility_report == []
    assert application.submitted_at is not None


@pytest.mark.parametrize(
    ("rule", "setup"),
    [
        ("min_age", lambda ctx: ctx["user"].__setattr__("date_of_birth", adult_birthdate(16))),
        ("verified_account", lambda ctx: ctx["user"].__setattr__("phone_verified_at", None)),
        (
            "residence",
            lambda ctx: ctx["fields"].__setitem__("department", Department.objects.get(code="NRD")),
        ),
        ("sector", lambda ctx: ctx["call_fields"].__setitem__("sectors", ["tech"])),
        ("max_amount", lambda ctx: ctx["fields"].__setitem__("amount_requested", D("200000"))),
        (
            "staff_exclusion",
            lambda ctx: ExcludedPerson.objects.create(
                phone_number=ctx["user"].phone_number, full_name="X", relation="cousin"
            ),
        ),
        ("minimum_file", lambda ctx: ctx["fields"].__setitem__("description", "trop court")),
    ],
)
def test_each_rule_reports_its_failure(rule, setup, make_call, applicant):
    ctx = {"user": applicant, "fields": dict(FILLED), "call_fields": {}}
    setup(ctx)
    applicant.save()
    call = make_call(**ctx["call_fields"])
    application = services.start_application(call, applicant, **ctx["fields"])
    services.add_document(application, "business_plan", pdf_file())
    services.submit(application)
    assert application.status == Application.Status.INELIGIBLE
    assert failed_rules(application) == [rule]


def test_cooldown_rule_and_missing_documents(make_application, make_call, applicant):
    first = make_application()
    Application.objects.filter(pk=first.pk).update(
        status=Application.Status.FUNDED, decided_at=timezone.now()
    )
    other = make_call(title="Appel 2")
    second = services.start_application(other, applicant, **FILLED)
    services.submit(second)  # ni carence respectée, ni plan d'affaires
    assert set(failed_rules(second)) == {"cooldown", "minimum_file"}


def test_disabled_rule_and_params(make_call, applicant):
    call = make_call()
    call.rules.filter(kind="min_age").update(params={"min_age": 40})
    applicant.date_of_birth = adult_birthdate(30)
    applicant.save()
    application = services.start_application(call, applicant, **FILLED)
    services.add_document(application, "business_plan", pdf_file())
    services.submit(application)
    assert failed_rules(application) == ["min_age"]
    call.rules.filter(kind="min_age").update(is_active=False)
    assert services.check_eligibility(application) == []


def test_application_lifecycle_guards(make_application, call, applicant, make_call):
    draft = make_application(submit=False)
    services.update_application(draft, project_name="Boulangerie Lakay 2")
    with pytest.raises(BusinessError) as exc:
        services.start_application(call, applicant, **FILLED)
    assert exc.value.code == "already_applied"
    services.submit(draft)
    for action in (
        lambda: services.update_application(draft, jobs_expected=9),
        lambda: services.add_document(draft, "photo", pdf_file()),
        lambda: services.submit(draft),
    ):
        with pytest.raises(BusinessError):
            action()
    closed = make_call(title="Fermé")
    closed.opens_at = timezone.now() + timedelta(days=3)
    closed.save()
    with pytest.raises(BusinessError) as exc:
        services.start_application(closed, applicant, **FILLED)
    assert exc.value.code == "call_closed"


def test_department_is_required(call, make_player):
    homeless = make_player(department=None)
    with pytest.raises(BusinessError) as exc:
        services.start_application(call, homeless, **FILLED)
    assert exc.value.code == "department_required"


def test_manual_eligibility_review(make_application, admins):
    application = make_application(description="court")
    assert application.status == Application.Status.INELIGIBLE
    with pytest.raises(BusinessError):
        services.override_eligibility(application, admins[0], eligible=True, reason=" ")
    services.override_eligibility(
        application, admins[0], eligible=True, reason="Description complétée par courrier"
    )
    assert application.status == Application.Status.ELIGIBLE
    services.reject_application(application, admins[0], "Hors sujet")
    with pytest.raises(BusinessError):
        services.override_eligibility(application, admins[0], eligible=True, reason="x")
    with pytest.raises(BusinessError):
        services.reject_application(application, admins[0], "encore")


# --- Notation ----


def test_scoring_requires_a_declaration_without_conflict(
    make_application, evaluators, grid, applicant
):
    application = make_application()
    points = {c.pk: 5 for c in grid.criteria.all()}
    with pytest.raises(BusinessError) as exc:
        services.score(application, evaluators[0], points)
    assert exc.value.code == "declaration_required"
    services.declare(application, evaluators[0], has_conflict=True)
    with pytest.raises(BusinessError) as exc:
        services.score(application, evaluators[0], points)
    assert exc.value.code == "conflict_of_interest"
    with pytest.raises(BusinessError):
        services.declare(application, evaluators[0], has_conflict=False)
    with pytest.raises(BusinessError) as exc:
        services.score(application, applicant, points)
    assert exc.value.code == "self_scoring"
    services.declare(application, evaluators[1], has_conflict=False)
    with pytest.raises(BusinessError) as exc:
        services.score(application, evaluators[1], dict(list(points.items())[:2]))
    assert exc.value.code == "incomplete_scores"
    with pytest.raises(BusinessError) as exc:
        services.score(application, evaluators[1], {k: 11 for k in points})
    assert exc.value.code == "invalid_points"


def test_weighted_average_over_evaluators(make_application, evaluators, grid):
    application = make_application()
    criteria = list(grid.criteria.order_by("order"))  # poids 25, 25, 20, 15, 15
    for evaluator, values in zip(evaluators, ([10, 10, 10, 10, 10], [10, 0, 5, 5, 5]), strict=True):
        services.declare(application, evaluator, has_conflict=False)
        services.score(
            application, evaluator, {c.pk: v for c, v in zip(criteria, values, strict=True)}
        )
    # moyennes : 10, 5, 7.5, 7.5, 7.5 → (25 + 12.5 + 15 + 11.25 + 11.25) = 75
    assert application.total_score == D("75.00")
    assert application.status == Application.Status.SCORED


def test_ranking_orders_by_score(make_application, make_player, evaluators, grid):
    low = make_application()
    high = make_application(user=make_player(phone_verified_at=timezone.now()))
    for application, value in ((low, 4), (high, 9)):
        services.declare(application, evaluators[0], has_conflict=False)
        services.score(application, evaluators[0], {c.pk: value for c in grid.criteria.all()})
    assert list(services.ranking(low.call)) == [high, low]


def test_only_eligible_applications_are_scored(make_application, evaluators, grid):
    application = make_application(description="court")
    services.declare(application, evaluators[0], has_conflict=False)
    with pytest.raises(BusinessError) as exc:
        services.score(application, evaluators[0], {c.pk: 5 for c in grid.criteria.all()})
    assert exc.value.code == "not_scorable"
    assert services.compute_total(application) == D("0.00")


# --- Sélection à deux administrateurs ----


def test_selection_needs_a_second_admin(scored, admins):
    approval = services.propose_selection(
        scored, admins[0], amount="100000", tranches=["60000", "40000"], reason="Meilleur dossier"
    )
    scored.refresh_from_db()
    assert scored.status == Application.Status.SELECTION_PENDING
    with pytest.raises(BusinessError):
        approve(approval, admins[0])
    approve(approval, admins[1])
    scored.refresh_from_db()
    assert scored.status == Application.Status.SELECTED and scored.decided_at
    assert list(scored.disbursements.values_list("tranche", "amount")) == [
        (1, D("60000.00")),
        (2, D("40000.00")),
    ]


def test_rejected_selection_goes_back_to_scored(scored, admins):
    approval = services.propose_selection(scored, admins[0], amount="100000", tranches=["100000"])
    reject(approval, admins[1], "Montant trop élevé")
    scored.refresh_from_db()
    assert scored.status == Application.Status.SCORED and scored.amount_granted is None


@pytest.mark.parametrize(
    ("amount", "tranches", "code"),
    [
        ("100000", ["60000", "30000"], "invalid_tranches"),
        ("100000", [], "invalid_tranches"),
        ("160000", ["160000"], "above_cap"),
    ],
)
def test_selection_validation(scored, admins, amount, tranches, code):
    with pytest.raises(BusinessError) as exc:
        services.propose_selection(scored, admins[0], amount=amount, tranches=tranches)
    assert exc.value.code == code


def test_selection_respects_the_envelope(
    scored, make_application, make_player, admins, evaluators, grid
):
    scored.call.envelope = D("150000")
    scored.call.save()
    services.propose_selection(scored, admins[0], amount="100000", tranches=["100000"])
    other = make_application(user=make_player(phone_verified_at=timezone.now()))
    services.declare(other, evaluators[0], has_conflict=False)
    services.score(other, evaluators[0], {c.pk: 5 for c in grid.criteria.all()})
    with pytest.raises(BusinessError) as exc:
        services.propose_selection(other, admins[0], amount="60000", tranches=["60000"])
    assert exc.value.code == "envelope_exceeded"
    with pytest.raises(BusinessError) as exc:
        services.propose_selection(scored, admins[0], amount="1", tranches=["1"])
    assert exc.value.code == "not_scored"


def test_execution_fails_if_selection_no_longer_pending(scored, admins):
    approval = services.propose_selection(scored, admins[0], amount="100000", tranches=["100000"])
    Application.objects.filter(pk=scored.pk).update(status=Application.Status.REJECTED)
    with pytest.raises(BusinessError):
        approve(approval, admins[1])
    assert Approval.objects.get(pk=approval.pk).status == Approval.Status.FAILED


# --- Décaissements ----


@pytest.fixture
def selected(scored, admins):
    approval = services.propose_selection(
        scored, admins[0], amount="100000", tranches=["60000", "40000"]
    )
    approve(approval, admins[1])
    scored.refresh_from_db()
    return scored


def clear_cooldown():
    WithdrawalAttempt.objects.update(created_at=timezone.now() - timedelta(minutes=5))


def disburse(disbursement, admins, **kwargs):
    approval = services.request_disbursement(disbursement, admins[0], method="moncash", **kwargs)
    approve(approval, admins[1])
    disbursement.refresh_from_db()
    return disbursement


def test_disbursement_flow_through_the_withdrawal_queue(selected, admins, fund_money):
    account = fund_money()
    first, second = selected.disbursements.all()
    with pytest.raises(BusinessError) as exc:
        services.request_disbursement(second, admins[0], method="moncash", justification="x")
    assert exc.value.code == "previous_tranche"

    first = disburse(first, admins)
    assert first.status == Disbursement.Status.SENDING
    withdrawal = first.withdrawal
    assert withdrawal.purpose == "fund" and withdrawal.reference.startswith("FD-")
    assert withdrawal.user == selected.applicant
    assert account.balance() == D("500000") - D("60000") - withdrawal.estimated_fee

    assert payments.process_next_withdrawal().status == Withdrawal.Status.SUCCEEDED
    first.refresh_from_db()
    selected.refresh_from_db()
    assert first.status == Disbursement.Status.PAID and first.paid_at
    assert selected.status == Application.Status.FUNDED
    assert LedgerAccount.objects.get(code="payouts_locked").balance() == 0
    assert check_ledger() == []

    with pytest.raises(BusinessError) as exc:
        services.request_disbursement(second, admins[0], method="moncash")
    assert exc.value.code == "justification_required"
    clear_cooldown()
    second = disburse(
        second, admins, justification="Four acheté, factures jointes.", recipient="50938887777"
    )
    assert second.withdrawal.recipient == "50938887777"
    payments.process_next_withdrawal()
    second.refresh_from_db()
    assert second.status == Disbursement.Status.PAID
    with pytest.raises(BusinessError) as exc:
        services.request_disbursement(second, admins[0], method="moncash")
    assert exc.value.code == "not_planned"


def test_failed_payout_returns_money_to_the_fund(selected, admins, fund_money):
    account = fund_money()
    first = disburse(selected.disbursements.first(), admins)
    payments.cancel_withdrawal(first.withdrawal, admins[0], "Numéro erroné")
    first.refresh_from_db()
    assert first.status == Disbursement.Status.FAILED and first.withdrawal is None
    assert account.balance() == D("500000")
    retried = disburse(first, admins, recipient="50938887777")  # une tranche échouée se relance
    assert retried.status == Disbursement.Status.SENDING
    assert check_ledger() == []


def test_insufficient_fund_fails_the_approval(selected, admins, fund_money):
    fund_money("1000")
    first = selected.disbursements.first()
    approval = services.request_disbursement(first, admins[0], method="moncash")
    with pytest.raises(BusinessError):
        approve(approval, admins[1])
    first.refresh_from_db()
    assert first.status == Disbursement.Status.PLANNED and first.approval is None


def test_rejected_disbursement_returns_to_planned(selected, admins):
    first = selected.disbursements.first()
    approval = services.request_disbursement(first, admins[0], method="natcash")
    reject(approval, admins[1], "Attendre la formation")
    first.refresh_from_db()
    assert first.status == Disbursement.Status.PLANNED


def test_unrelated_withdrawal_is_ignored(player):
    services.on_payout_completed(Withdrawal(pk=999999, status=Withdrawal.Status.SUCCEEDED))


# --- Suivi et Histoires ----


def test_follow_up_rules(selected, admins, fund_money, applicant):
    with pytest.raises(BusinessError) as exc:
        services.add_follow_up(selected, applicant, kind="report", text="Début")
    assert exc.value.code == "not_funded"
    fund_money()
    disburse(selected.disbursements.first(), admins)
    payments.process_next_withdrawal()
    selected.refresh_from_db()
    photo = SimpleUploadedFile(
        "p.gif", b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", content_type="image/gif"
    )
    services.add_follow_up(
        selected,
        applicant,
        kind="report",
        text="Ouverture faite",
        jobs_created=3,
        revenue=D("45000"),
        photos=[photo],
    )
    selected.refresh_from_db()
    assert selected.status == Application.Status.FOLLOW_UP
    for user, kind in ((admins[0], "report"), (applicant, "visit")):
        with pytest.raises(BusinessError) as exc:
            services.add_follow_up(selected, user, kind=kind, text="x")
        assert exc.value.code == "forbidden"
    services.add_follow_up(selected, admins[0], kind="closure", text="Projet autonome")
    selected.refresh_from_db()
    assert selected.status == Application.Status.CLOSED
    assert ProjectFollowUp.objects.filter(application=selected).count() == 2


def test_story_requires_written_consent(admins, selected):
    story = Story.objects.create(application=selected, title="Le pain de Lakay", body="Récit")
    with pytest.raises(BusinessError) as exc:
        services.publish_story(story, admins[0])
    assert exc.value.code == "consent_required"
    story.consent_file = SimpleUploadedFile("consent.pdf", b"%PDF")
    story.consent_date = timezone.localdate()
    story.save()
    services.publish_story(story, admins[0])
    assert story.is_published and story.published_at
