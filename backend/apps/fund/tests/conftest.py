from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.core.models import Department
from apps.fund import services
from apps.fund.models import FundCall, ScoringGrid
from apps.wallet.models import LedgerAccount, LedgerEntry
from apps.wallet.services import Line, post_entry, system_account

D = Decimal


@pytest.fixture
def admins(django_user_model):
    users = []
    for phone in ("50937900001", "50937900002"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True)
        user.groups.add(Group.objects.get(name="admin"))
        users.append(user)
    return users


@pytest.fixture
def evaluators(django_user_model):
    users = []
    for phone in ("50937900011", "50937900012"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True)
        user.groups.add(Group.objects.get(name="fund_manager"))
        users.append(user)
    return users


@pytest.fixture
def grid(db):
    return ScoringGrid.objects.get(name="Grille standard")


@pytest.fixture
def make_call(grid, admins):
    def factory(**overrides):
        now = timezone.now()
        values = {
            "title": "Appel 2027 — Ouest",
            "description": "Financer des micro-entreprises.",
            "opens_at": now - timedelta(days=1),
            "closes_at": now + timedelta(days=30),
            "envelope": D("300000"),
            "max_amount_per_project": D("150000"),
            "sectors": [],
            "required_documents": ["business_plan"],
            "grid": grid,
        }
        values.update(overrides)
        call = FundCall.objects.create(**values)
        return services.publish_call(call, admins[0])

    return factory


@pytest.fixture
def call(make_call):
    return make_call()


@pytest.fixture
def applicant(make_player):
    return make_player(phone_verified_at=timezone.now())


def pdf_file(name="plan.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


FILLED = {
    "project_name": "Boulangerie Lakay",
    "sector": "agrifood",
    "description": "x" * 250,
    "budget_total": D("180000"),
    "amount_requested": D("100000"),
    "use_of_funds": "Four, farine, local.",
    "jobs_expected": 4,
}


@pytest.fixture
def make_application(call, applicant):
    def factory(submit=True, target_call=None, user=None, **overrides):
        application = services.start_application(
            target_call or call, user or applicant, **{**FILLED, **overrides}
        )
        services.add_document(application, "business_plan", pdf_file())
        if submit:
            services.submit(application)
        return application

    return factory


@pytest.fixture
def scored(make_application, evaluators, grid):
    """Candidature éligible notée par un évaluateur (8/10 partout)."""
    application = make_application()
    services.declare(application, evaluators[0], has_conflict=False)
    points = {c.pk: 8 for c in grid.criteria.all()}
    return services.score(application, evaluators[0], points)


@pytest.fixture
def fund_money(db):
    """Alimente le Fonds de l'Ouest (comme le feraient les ventes)."""

    def factory(amount="500000", code="OUE"):
        from apps.accounting.services import fund_account

        post_entry(
            LedgerEntry.Kind.FUND_TOPUP,
            f"TEST-FUND-{code}-{amount}",
            [
                Line(system_account(LedgerAccount.OPERATOR_CONTRIBUTIONS), debit=D(amount)),
                Line(fund_account(code), credit=D(amount)),
            ],
        )
        return fund_account(code)

    return factory


@pytest.fixture
def west():
    return Department.objects.get(code="OUE")


def adult_birthdate(years):
    today = date.today()
    return today.replace(year=today.year - years) - timedelta(days=1)
