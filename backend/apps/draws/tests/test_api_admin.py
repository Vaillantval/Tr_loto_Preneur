import json
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from apps.accounting.models import RevenueSplitRule
from apps.audit.models import Approval
from apps.draws import services
from apps.draws.models import Draw, DrawPool
from apps.payments.gateway import FakeGateway

from .conftest import close_and_draw

pytestmark = pytest.mark.django_db
D = Decimal


def order(client, draw, quantity=2, **extra):
    return client.post(
        "/api/v1/orders/",
        {"draw": str(draw.public_id), "quantity": quantity, **extra},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )


def test_draw_list_and_detail(api_client, make_draw):
    open_draw = make_draw()
    make_draw(open_now=False, status="draft", name="Brouillon caché")
    data = api_client.get("/api/v1/draws/").json()["results"]
    assert [d["name"] for d in data] == ["Tirage du dimanche"]
    assert api_client.get("/api/v1/draws/?status=published").json()["results"] == []
    assert (
        len(api_client.get("/api/v1/draws/?department=oue&geo_mode=departmental").json()["results"])
        == 1
    )
    detail = api_client.get(
        f"/api/v1/draws/{open_draw.public_id}/", HTTP_ACCEPT_LANGUAGE="ht"
    ).json()
    assert detail["seed_commitment"] == open_draw.seed_commitment
    assert len(detail["pools"]) == 10 and detail["rules"]["ticket_price"] == "25.00"
    assert detail["status_label"] == "Lavant louvri"
    proof = api_client.get(f"/api/v1/draws/{open_draw.public_id}/proof/").json()
    assert proof["seed_commitment"] == open_draw.seed_commitment and proof["lists"] == []
    results = api_client.get(f"/api/v1/draws/{open_draw.public_id}/results/")
    assert results.status_code == 404 and results.json()["code"] == "results_not_published"


def test_order_api_with_balance(auth_client, player, fund, make_draw):
    fund(player)
    draw = make_draw()
    response = order(auth_client, draw)
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["status"] == "paid" and len(data["tickets"]) == 2 and data["payment"] is None
    tickets = auth_client.get("/api/v1/tickets/").json()["results"]
    assert len(tickets) == 2 and tickets[0]["pool"] == "OUE"
    code = tickets[0]["code"]
    assert auth_client.get(f"/api/v1/tickets/{code}/").json()["code"] == code
    assert len(auth_client.get(f"/api/v1/tickets/?draw={draw.public_id}").json()["results"]) == 2
    assert auth_client.get(f"/api/v1/orders/{data['id']}/").json()["status"] == "paid"
    pools = auth_client.get(f"/api/v1/draws/{draw.public_id}/").json()["pools"]
    assert next(p for p in pools if p["key"] == "OUE")["tickets_sold"] == 2


def test_order_api_with_payment(auth_client, player, make_draw):
    draw = make_draw()
    data = order(auth_client, draw, quantity=1, payment_method="natcash").json()
    assert data["status"] == "pending_payment"
    assert data["payment"]["payment_url"].startswith("http://testserver/paiement/demo/")
    from apps.payments.models import Deposit

    deposit = Deposit.objects.get(public_id=data["payment"]["deposit"])
    assert deposit.method == "natcash"
    FakeGateway().mark_paid(deposit.reference)
    detail = auth_client.get(f"/api/v1/orders/{data['id']}/").json()
    assert detail["status"] == "paid" and len(detail["tickets"]) == 1


def test_order_api_errors(auth_client, player, make_draw, make_player):
    draw = make_draw()
    assert order(auth_client, draw, quantity=0).status_code == 400
    closed = make_draw(
        sales_close_at=timezone.now() - timedelta(minutes=1),
        sales_open_at=timezone.now() - timedelta(hours=2),
    )
    assert order(auth_client, closed).json()["code"] == "sales_closed"
    other = make_player()
    other_order, _deposit = services.purchase(other, draw, 1)
    assert auth_client.get(f"/api/v1/orders/{other_order.public_id}/").status_code == 404


def test_results_proof_and_prizes(
    api_client, auth_client, player, fund, make_draw, make_player, drand_ok, tmp_path
):
    fund(player)
    draw = make_draw()
    order(auth_client, draw, quantity=3)
    services.purchase(fund(make_player()), draw, 2)
    draw = close_and_draw(draw)
    results = api_client.get(f"/api/v1/draws/{draw.public_id}/results/").json()
    assert len(results["winners"]) == 1
    winner = results["winners"][0]
    assert winner["pool"] == "OUE" and winner["amount"] == "62.50"
    assert winner["player"] == services.pseudonym(draw, draw.prizes.get().user)

    proof = api_client.get(f"/api/v1/draws/{draw.public_id}/proof/").json()
    assert proof["seed_secret"] and proof["final_seed"] == draw.result.final_seed
    assert len(proof["pools"]) == 10

    # Vérification indépendante avec le script public
    from scripts import verify_draw

    path = tmp_path / "preuve.json"
    path.write_text(json.dumps(proof), encoding="utf-8")
    assert verify_draw.main([str(path)]) == 0
    tampered = {**proof, "winners": {**proof["winners"], "OUE": [99]}}
    assert verify_draw.verify(tampered)
    bad_list = json.loads(json.dumps(proof))
    bad_list["pools"][0]["csv"] += "999,LP-FAUX,x\n"
    errors = verify_draw.verify(bad_list)
    assert any("empreinte" in e for e in errors)
    bad_secret = {**proof, "seed_secret": "00" * 32}
    assert any("engagement" in e for e in verify_draw.verify(bad_secret))
    path.write_text(json.dumps(tampered), encoding="utf-8")
    assert verify_draw.main([str(path)]) == 1

    prizes = auth_client.get("/api/v1/prizes/").json()["results"]
    tickets = auth_client.get("/api/v1/tickets/").json()["results"]
    if prizes:
        assert prizes[0]["status"] == "credited"
        assert any(t["prize"] == "62.50" for t in tickets)
    assert {t["status"] for t in tickets} <= {"winner", "loser"}


def test_public_pages(client, make_draw, player, fund, drand_ok):
    fund(player)
    draw = make_draw()
    assert "Tirage du dimanche" in client.get("/").content.decode()
    assert "Tirage du dimanche" in client.get("/tirages/").content.decode()
    page = client.get(f"/ht/tirages/{draw.public_id}/").content.decode()
    assert draw.seed_commitment in page
    services.purchase(player, draw, 1)
    draw = close_and_draw(draw)
    page = client.get(f"/tirages/{draw.public_id}/").content.decode()
    assert "Gagnants" in page and ".pdf" in page
    draft = make_draw(open_now=False, status="draft")
    assert client.get(f"/tirages/{draft.public_id}/").status_code == 404


# --- Back-office ---------------------------------------------------------------------------------


@pytest.fixture
def admin_client(client, superuser):
    client.force_login(superuser)
    return client


def test_admin_create_schedule_open(admin_client, superuser):
    now = timezone.localtime()
    fmt = "%Y-%m-%d"
    response = admin_client.post(
        reverse("admin:draws_draw_add"),
        {
            "name": "Spécial fête",
            "sales_open_at_0": (now - timedelta(hours=1)).strftime(fmt),
            "sales_open_at_1": (now - timedelta(hours=1)).strftime("%H:%M:%S"),
            "sales_close_at_0": (now + timedelta(days=1)).strftime(fmt),
            "sales_close_at_1": "17:00:00",
            "draw_at_0": (now + timedelta(days=1)).strftime(fmt),
            "draw_at_1": "18:00:00",
            "geo_mode": "national",
            "draw_mode": "online",
            "department_choice": "residence",
            "ticket_price": "50",
            "prize_type": "fixed",
            "prize_amount": "10000",
            "winners_count": "3",
            "one_prize_per_player": "on",
            "max_tickets_per_player": "10",
            "min_tickets": "0",
            "below_threshold_action": "maintain",
            "physical_method": "Boules",
            "pools-TOTAL_FORMS": "0",
            "pools-INITIAL_FORMS": "0",
        },
    )
    assert response.status_code == 302, response.context["adminform"].form.errors
    draw = Draw.objects.get(name="Spécial fête")
    assert draw.status == "draft" and draw.created_by == superuser
    url = reverse("admin:draws_draw_changelist")
    admin_client.post(url, {"action": "schedule_draws", "_selected_action": [draw.pk]})
    admin_client.post(url, {"action": "open_sales_now", "_selected_action": [draw.pk]})
    draw.refresh_from_db()
    assert draw.status == "open" and draw.pools.get().key == "NATIONAL"
    page = admin_client.get(reverse("admin:draws_draw_change", args=[draw.pk])).content.decode()
    assert draw.seed_commitment in page
    # deuxième ouverture refusée, message d'erreur sans plantage
    response = admin_client.post(
        url, {"action": "open_sales_now", "_selected_action": [draw.pk]}, follow=True
    )
    assert "programmé" in response.content.decode()


def test_admin_threshold_and_cancellation(
    admin_client, make_draw, make_player, fund, django_user_model
):
    draw = make_draw(min_tickets=5)
    services.purchase(fund(make_player()), draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    services.close_sales(Draw.objects.get(pk=draw.pk))
    DrawPool.objects.filter(draw=draw, key="OUE").update(decision="cancel_refund")
    url = reverse("admin:draws_draw_changelist")
    admin_client.post(url, {"action": "apply_threshold_decisions", "_selected_action": [draw.pk]})
    draw.refresh_from_db()
    assert draw.status == "closed"
    assert draw.pools.get(key="OUE").status == "cancelled"

    admin_client.post(
        url,
        {
            "action": "request_cancellation",
            "_selected_action": [draw.pk],
            "reason": "Panne électrique",
            "mode": "refund",
        },
    )
    approval = Approval.objects.get(action="draw.cancel")
    assert approval.reason == "Panne électrique"
    second = django_user_model.objects.create_user(
        "50937900009", "x", is_staff=True, is_superuser=True
    )
    second.groups.add(Group.objects.get(name="admin"))
    admin_client.post(
        reverse("admin:audit_approval_changelist"),
        {"action": "approve_selected", "_selected_action": [approval.pk]},
    )
    assert Draw.objects.get(pk=draw.pk).status == "closed"  # même admin : refusé
    admin_client.force_login(second)
    admin_client.post(
        reverse("admin:audit_approval_changelist"),
        {"action": "approve_selected", "_selected_action": [approval.pk]},
    )
    assert Draw.objects.get(pk=draw.pk).status == "cancelled"
    for name in ("order", "ticket", "drawcancellation"):
        assert admin_client.get(reverse(f"admin:draws_{name}_changelist")).status_code == 200
    assert admin_client.get(reverse("admin:prizes_prize_changelist")).status_code == 200
    assert (
        admin_client.get(reverse("admin:accounting_saleallocation_changelist")).status_code == 200
    )


def test_admin_reject_approval(admin_client, make_draw, superuser):
    draw = make_draw()
    approval = services.request_cancellation(draw, superuser, "Test")
    admin_client.post(
        reverse("admin:audit_approval_changelist"),
        {"action": "reject_selected", "_selected_action": [approval.pk]},
    )
    approval.refresh_from_db()
    assert approval.status == "rejected"


def test_revenue_rule_admin_locks_rules_in_force(admin_client):
    rule = RevenueSplitRule.objects.get()
    page = admin_client.get(reverse("admin:accounting_revenuesplitrule_change", args=[rule.pk]))
    assert "readonly" in page.content.decode()
    response = admin_client.post(
        reverse("admin:accounting_revenuesplitrule_add"),
        {
            "name": "Mauvaise",
            "valid_from_0": "2030-01-01",
            "valid_from_1": "00:00:00",
            "prize_pct": "60",
            "fund_pct": "25",
            "taxes_pct": "10",
            "operations_pct": "10",
            "reserve_pct": "5",
        },
    )
    assert "100" in response.content.decode() and response.status_code == 200
    admin_client.post(
        reverse("admin:accounting_revenuesplitrule_add"),
        {
            "name": "Future",
            "valid_from_0": "2030-01-01",
            "valid_from_1": "00:00:00",
            "prize_pct": "40",
            "fund_pct": "35",
            "taxes_pct": "10",
            "operations_pct": "10",
            "reserve_pct": "5",
        },
    )
    future = RevenueSplitRule.objects.get(name="Future")
    assert not future.is_locked and RevenueSplitRule.current() == rule


def test_template_admin(admin_client):
    assert admin_client.get(reverse("admin:draws_drawtemplate_add")).status_code == 200
