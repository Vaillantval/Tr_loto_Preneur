import hashlib
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.test import TestCase
from django.utils import timezone

from apps.draws import drand, services
from apps.draws.models import Draw
from apps.wallet.services import credit_deposit


@pytest.fixture
def make_draw(db):
    def factory(open_now=True, **overrides):
        now = timezone.now()
        values = {
            "name": "Tirage du dimanche",
            "ticket_price": Decimal("25"),
            "prize_type": "percent",
            "prize_percent": Decimal("50"),
            "winners_count": 1,
            "geo_mode": "departmental",
            "sales_open_at": now - timedelta(hours=1),
            "sales_close_at": now + timedelta(hours=1),
            "draw_at": now + timedelta(hours=2),
            "status": Draw.Status.SCHEDULED,
        }
        values.update(overrides)
        draw = Draw.objects.create(**values)
        if open_now:
            draw = services.open_sales(draw)
        return draw

    return factory


@pytest.fixture
def fund(db):
    def factory(user, amount="1000"):
        credit_deposit(user, Decimal(amount), f"DEP-TEST-{user.pk}-{amount}")
        return user

    return factory


def fake_beacon(round_number):
    signature = hashlib.sha256(f"sig-{round_number}".encode()).hexdigest() * 3
    randomness = hashlib.sha256(bytes.fromhex(signature)).hexdigest()
    return drand.Beacon(round_number, randomness, signature)


@pytest.fixture
def drand_ok():
    with mock.patch.object(drand, "fetch", side_effect=fake_beacon) as patched:
        yield patched


def close_and_draw(draw):
    """Clôture puis tire un tirage en ligne, comme le ferait la tâche périodique."""
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now() - timedelta(seconds=1))
    draw.refresh_from_db()
    with TestCase.captureOnCommitCallbacks(execute=True):  # PDF des listes (file « files »)
        draw = services.close_sales(draw)
    if draw.status == Draw.Status.CLOSED:
        later = draw.draw_at + timedelta(seconds=10)
        draw = services.run_online_draw(draw, now=later)
    return draw
