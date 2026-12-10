"""Dépôts et retraits notifiés au joueur (lot 7)."""

from decimal import Decimal

import pytest

from apps.notifications.models import Notification
from apps.payments import services
from apps.payments.gateway import FakeGateway
from apps.wallet.services import credit_deposit

pytestmark = pytest.mark.django_db


def test_deposit_confirmation_is_notified(player, send_now):
    deposit = services.create_deposit(player, Decimal("500"), "moncash")
    FakeGateway().mark_paid(deposit.reference)
    services.confirm_deposit(deposit)
    note = Notification.objects.get(user=player, event="deposit.confirmed", channel="in_app")
    assert "500 HTG" in note.body


def test_withdrawal_outcomes_are_notified(player, send_now, superuser):
    credit_deposit(player, Decimal("1000"), "DEP-NOTIF-1")
    withdrawal = services.request_withdrawal(player, Decimal("200"), "moncash", player.phone_number)
    services.process_next_withdrawal()
    success = Notification.objects.get(user=player, event="withdrawal.succeeded", channel="in_app")
    assert "200 HTG" in success.body and player.phone_number[-4:] in success.body
    withdrawal.refresh_from_db()
    assert withdrawal.status == "succeeded"

    second = services.request_withdrawal(player, Decimal("100"), "natcash", player.phone_number)
    services.cancel_withdrawal(second, superuser, "Numéro bloqué")
    failed = Notification.objects.get(user=player, event="withdrawal.failed", channel="in_app")
    assert "Numéro bloqué" in failed.body
    assert any("Numéro bloqué" in m["body"] for m in send_now["sms"])
