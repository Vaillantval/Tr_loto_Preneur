"""Les événements des tirages atteignent les joueurs (lot 7)."""

import pytest
from django.contrib.auth.models import Group

from apps.audit import approvals
from apps.draws import services
from apps.notifications.models import Notification, PushToken

from .conftest import close_and_draw

pytestmark = pytest.mark.django_db


def events_of(user, channel="in_app"):
    return list(
        Notification.objects.filter(user=user, channel=channel)
        .order_by("created_at", "id")
        .values_list("event", flat=True)
    )


@pytest.fixture
def two_admins(django_user_model):
    users = []
    for phone in ("50937900101", "50937900102"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True)
        user.groups.add(Group.objects.get(name="admin"))
        users.append(user)
    return users


def test_purchase_results_and_prize(make_draw, make_player, fund, drand_ok, send_now):
    winner, loser = make_player(), make_player()
    PushToken.objects.create(user=winner, token="fid-w")
    for user in (winner, loser):
        fund(user)
    draw = make_draw(winners_count=1)
    services.purchase(winner, draw, 1)
    receipt = Notification.objects.get(user=winner, event="order.paid", channel="in_app")
    assert "LP-" in receipt.body and draw.name in receipt.title
    services.purchase(loser, draw, 1)
    draw = close_and_draw(draw)
    assert draw.status == "published"
    won = {n.user_id for n in Notification.objects.filter(event="prize.won", channel="in_app")}
    assert len(won) == 1
    winner_user = winner if winner.pk in won else loser
    other = loser if winner_user is winner else winner
    assert events_of(winner_user)[-1] == "prize.won"
    assert events_of(other)[-1] == "draw.results"
    assert "draw.results" not in events_of(winner_user)
    sms = [m for m in send_now["sms"] if m["to"] == winner_user.phone_number]
    assert len(sms) == 1 and "LotoWallet" in sms[0]["body"]
    if winner_user is winner:
        assert any(p["token"] == "fid-w" for p in send_now["push"])


def test_cancellation_notifies_ticket_holders(make_draw, player, fund, two_admins, send_now):
    fund(player)
    draw = make_draw()
    services.purchase(player, draw, 2)
    approval = services.request_cancellation(draw, two_admins[0], "Incident technique")
    approvals.approve(approval, two_admins[1])
    note = Notification.objects.get(user=player, event="draw.cancelled", channel="in_app")
    assert "Incident technique" in note.body and "rembours" in note.body
    assert any("Incident technique" in m["body"] for m in send_now["sms"])


def test_threshold_decision_is_notified(make_draw, make_player, fund, superuser, send_now):
    from apps.core.models import Department

    north = make_player(department=Department.objects.get(code="NRD"))
    fund(north)
    draw = make_draw(min_tickets=2, below_threshold_action="cancel_refund")
    services.purchase(north, draw, 1)
    draw = services.close_sales(draw)
    assert draw.status == "decision_required"
    services.apply_threshold_decisions(draw, {}, superuser)
    note = Notification.objects.get(user=north, event="draw.decision", channel="in_app")
    assert "rembours" in note.body
