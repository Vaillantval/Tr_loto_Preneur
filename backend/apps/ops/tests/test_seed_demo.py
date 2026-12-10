import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.accounts.models import User
from apps.draws.models import Draw, Ticket
from apps.wallet.services import check_ledger

pytestmark = pytest.mark.django_db


def test_seed_demo_is_idempotent():
    call_command("seed_demo", "--admin-password", "Demo-admin-2026!", "--players", "6")
    call_command("seed_demo", "--admin-password", "Demo-admin-2026!", "--players", "6")
    assert User.objects.filter(is_staff=True).count() == 2
    assert User.objects.filter(phone_number__startswith="5093100").count() == 6
    draws = Draw.objects.filter(name__startswith="Démo")
    assert sorted(draws.values_list("draw_mode", flat=True)) == ["online", "physical"]
    assert all(d.status == "open" for d in draws)
    assert Ticket.objects.filter(draw__in=draws).count() >= 12
    assert check_ledger() == []


@override_settings(IS_DEMO_ENVIRONMENT=False)
def test_seed_demo_refuses_production():
    with pytest.raises(CommandError):
        call_command("seed_demo", "--admin-password", "x")
