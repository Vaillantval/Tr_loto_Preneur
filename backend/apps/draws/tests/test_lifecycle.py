import threading
from datetime import timedelta
from decimal import Decimal
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import ValidationError
from django.db import connections
from django.utils import timezone

from apps.accounting.models import SaleAllocation
from apps.audit import approvals
from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessError
from apps.core.models import Department, Page
from apps.draws import drand, engine, services
from apps.draws.models import Draw, DrawPool, DrawTemplate, Order, Ticket
from apps.payments.gateway import FakeGateway
from apps.payments.services import confirm_deposit
from apps.prizes.models import Prize
from apps.prizes.services import expire_unclaimed
from apps.wallet.models import LedgerAccount
from apps.wallet.services import balances, check_ledger, system_account

from .conftest import close_and_draw

pytestmark = pytest.mark.django_db
D = Decimal


def dept(code):
    return Department.objects.get(code=code)


# --- Ouverture et configuration figée --------------------------------------------------------


def test_open_sales_freezes_config_and_commits_seed(make_draw):
    draw = make_draw()
    assert draw.status == "open"
    assert draw.pools.count() == 10 and draw.pool_order[0] == "ART"
    assert draw.config_hash == engine.sha256_hex(services.canonical_json(draw.frozen_config))
    assert draw.seed_commitment == engine.commitment(draw.result.seed_secret)
    assert drand.round_time(draw.drand_round) >= draw.draw_at.timestamp()
    assert drand.round_time(draw.drand_round) - draw.draw_at.timestamp() < 3
    draw.ticket_price = D("50")
    with pytest.raises(ValidationError):
        draw.save()
    with pytest.raises(BusinessError):
        services.open_sales(draw)


def test_national_draw_has_one_pool(make_draw):
    draw = make_draw(geo_mode="national")
    assert list(draw.pools.values_list("key", flat=True)) == ["NATIONAL"]


def test_schedule_requires_valid_config(make_draw, superuser):
    draw = make_draw(open_now=False, status="draft", prize_type="fixed", prize_amount=None)
    with pytest.raises(ValidationError):
        services.schedule(draw, superuser)
    draw.prize_amount = D("25000")
    draw.save()
    assert services.schedule(draw, superuser).status == "scheduled"
    with pytest.raises(BusinessError):
        services.schedule(draw, superuser)
    with pytest.raises(ValidationError):
        make_draw(open_now=False, draw_mode="physical", location="").full_clean()


# --- Achat -----------------------------------------------------------------------------------


def test_purchase_with_balance_allocates_sale(make_draw, player, fund):
    fund(player)
    draw = make_draw()
    order, deposit = services.purchase(player, draw, 4)
    assert deposit is None and order.status == "paid"
    tickets = list(order.tickets.all())
    assert len(tickets) == 4 and all(t.pool.key == "OUE" for t in tickets)
    assert tickets[0].code.startswith("LP-") and "-OUE-" in tickets[0].code
    assert balances(player).available == D("900")
    allocation = SaleAllocation.objects.get(order=order)
    # 50 % au prix (gain en pourcentage) ; le reste au prorata 25/10/10/5
    assert allocation.breakdown["prize"] == "50.00"
    assert sum(D(v) for k, v in allocation.breakdown.items() if k != "fund_account") == D("100")
    assert allocation.breakdown["fund_account"] == "fund:oue"
    assert system_account("draw_sales").balance() == D("0")
    assert check_ledger() == []


def test_purchase_rules(make_draw, player, fund, make_player):
    fund(player)
    draw = make_draw(max_tickets_per_player=3, department_choice="free")
    with pytest.raises(BusinessError, match="département"):
        services.purchase(player, draw, 1)
    with pytest.raises(BusinessError) as exc:
        services.purchase(player, draw, 1, department_code="XXX")
    assert exc.value.code == "department_unavailable"
    services.purchase(player, draw, 2, department_code="NRD")
    with pytest.raises(BusinessError) as exc:
        services.purchase(player, draw, 2, department_code="SUD")
    assert exc.value.code == "ticket_limit"
    with pytest.raises(BusinessError):
        services.purchase(player, draw, 0)

    homeless = make_player(department=None)
    fund(homeless)
    residence_draw = make_draw()
    with pytest.raises(BusinessError) as exc:
        services.purchase(homeless, residence_draw, 1)
    assert exc.value.code == "department_required"

    player.self_excluded_until = timezone.now() + timedelta(days=1)
    player.save()
    with pytest.raises(BusinessError) as exc:
        services.purchase(player, residence_draw, 1)
    assert exc.value.code == "self_excluded"


def test_purchase_requires_current_terms(make_draw, player, fund):
    fund(player)
    page = Page.objects.get(slug="reglement-du-jeu")
    page.publish_new_version()
    with pytest.raises(BusinessError) as exc:
        services.purchase(player, make_draw(), 1)
    assert exc.value.code == "terms_required"


def test_purchase_after_close_is_refused(make_draw, player, fund):
    fund(player)
    draw = make_draw(
        sales_close_at=timezone.now() - timedelta(minutes=1),
        sales_open_at=timezone.now() - timedelta(hours=2),
    )
    with pytest.raises(BusinessError) as exc:
        services.purchase(player, draw, 1)
    assert exc.value.code == "sales_closed"


def test_purchase_without_balance_goes_through_deposit(make_draw, player):
    draw = make_draw()
    order, deposit = services.purchase(player, draw, 2, payment_method="moncash")
    assert order.status == "pending_payment"
    assert deposit.amount == D("50") and deposit.order == order  # minimum de dépôt : 50 HTG
    FakeGateway().mark_paid(deposit.reference)
    confirm_deposit(deposit)
    order.refresh_from_db()
    assert order.status == "paid" and order.tickets.count() == 2
    assert balances(player).available == D("0")


def test_deposit_confirmed_after_close_keeps_money(make_draw, player):
    draw = make_draw()
    order, deposit = services.purchase(player, draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    services.close_sales(Draw.objects.get(pk=draw.pk))
    FakeGateway().mark_paid(deposit.reference)
    confirm_deposit(deposit)
    order.refresh_from_db()
    assert order.status == "failed"
    assert balances(player).available == D("50")


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_purchases_respect_ticket_limit(make_draw, make_player, fund):
    player = fund(make_player())
    draw = make_draw(max_tickets_per_player=1)
    results = []

    def buy():
        try:
            services.purchase(player, draw, 1)
            results.append("ok")
        except BusinessError:
            results.append("refused")
        finally:
            connections.close_all()

    threads = [threading.Thread(target=buy) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["ok", "refused", "refused"]
    assert Ticket.objects.filter(user=player).count() == 1


# --- Clôture et seuils --------------------------------------------------------------------------


def test_close_numbers_tickets_and_publishes_lists(
    make_draw, make_player, fund, django_capture_on_commit_callbacks
):
    draw = make_draw()
    a, b = fund(make_player()), fund(make_player())
    services.purchase(a, draw, 2)
    services.purchase(b, draw, 1)
    pending, _deposit = services.purchase(make_player(), draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    with django_capture_on_commit_callbacks() as callbacks:
        draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    assert draw.status == "closed"
    pool = draw.pools.get(key="OUE")
    assert not pool.snapshot.pdf  # produit par la file « files » après validation
    for callback in callbacks:
        callback()
    pool.snapshot.refresh_from_db()
    assert (pool.ticket_count, pool.sales_total) == (3, D("75"))
    rows = engine.parse_csv(pool.snapshot.csv)
    assert [r[0] for r in rows] == [1, 2, 3]
    assert pool.snapshot.sha256 == engine.sha256_hex(pool.snapshot.csv)
    assert pool.snapshot.pdf.name.endswith(".pdf")
    assert rows[0][2] == services.pseudonym(draw, a)
    pending.refresh_from_db()
    assert pending.status == "failed"
    with pytest.raises(BusinessError):
        services.close_sales(draw)


def test_threshold_decisions(make_draw, make_player, fund, superuser):
    nxt = make_draw(
        draw_at=timezone.now() + timedelta(days=7),
        sales_close_at=timezone.now() + timedelta(days=6),
    )
    draw = make_draw(min_tickets=2, below_threshold_action="merge_national")
    players = {
        code: fund(make_player(department=dept(code))) for code in ("OUE", "NRD", "SUD", "ART")
    }
    services.purchase(players["OUE"], draw, 2)
    for code in ("NRD", "SUD", "ART"):
        services.purchase(players[code], draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    assert draw.status == "decision_required"
    below = set(draw.pools.filter(status="below_threshold").values_list("key", flat=True))
    assert "OUE" not in below and {"NRD", "SUD", "ART"} <= below
    assert draw.pools.get(key="NRD").decision == "merge_national"

    draw = services.apply_threshold_decisions(
        draw, {"NRD": "cancel_refund", "SUD": "carry_over", "ART": "maintain"}, superuser
    )
    assert draw.status == "closed"
    statuses = dict(draw.pools.values_list("key", "status"))
    assert statuses["NRD"] == "cancelled" and statuses["SUD"] == "carried_over"
    assert statuses["ART"] == "active" and statuses["NIP"] == "merged"
    assert balances(players["NRD"]).available == D("1000")
    moved = Ticket.objects.get(user=players["SUD"])
    assert moved.draw == nxt and moved.carried_from == draw
    national = draw.pools.get(key="NATIONAL")
    assert draw.pool_order[-1] == "NATIONAL" and national.winners_count == 6
    assert AuditLog.objects.filter(action="draw.threshold_decided").exists()
    with pytest.raises(BusinessError):
        services.apply_threshold_decisions(draw, {}, superuser)


def test_carry_over_needs_a_next_draw(make_draw, player, fund, superuser):
    fund(player)
    draw = make_draw(min_tickets=5, below_threshold_action="carry_over")
    services.purchase(player, draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    with pytest.raises(BusinessError) as exc:
        services.apply_threshold_decisions(draw, {"OUE": "carry_over"}, superuser)
    assert exc.value.code == "no_next_draw"
    with pytest.raises(BusinessError):
        services.apply_threshold_decisions(draw, {"OUE": "n'importe quoi"}, superuser)


def test_merged_pool_is_drawn(make_draw, make_player, fund, superuser, drand_ok):
    draw = make_draw(min_tickets=3, prize_type="fixed", prize_amount=D("1000"))
    a = fund(make_player(department=dept("NRD")))
    b = fund(make_player(department=dept("SUD")))
    services.purchase(a, draw, 1)
    services.purchase(b, draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    draw = services.apply_threshold_decisions(
        draw, {k: "merge_national" for k in ("NRD", "SUD")}, superuser
    )
    national = draw.pools.get(key="NATIONAL")
    assert national.ticket_count == 2 and national.prize_amount == D("2000")
    draw = services.run_online_draw(draw, now=draw.draw_at + timedelta(seconds=10))
    assert draw.status == "published"
    # un seul gain par joueur : 2 gagnants distincts se partagent 2 000 HTG
    assert sorted(Prize.objects.values_list("amount", flat=True)) == [D("1000"), D("1000")]


# --- Tirage en ligne et gains ------------------------------------------------------------------


def test_online_draw_end_to_end(make_draw, make_player, fund, drand_ok):
    draw = make_draw(winners_count=2)
    players = [fund(make_player()) for _ in range(5)]
    for player in players:
        services.purchase(player, draw, 2)
    draw = close_and_draw(draw)
    assert draw.status == "published" and draw.published_at
    result = draw.result
    pool = draw.pools.get(key="OUE")
    assert pool.prize_total == D("125.00")  # 50 % de 250 HTG
    prizes = list(Prize.objects.filter(draw=draw).order_by("rank"))
    assert [p.amount for p in prizes] == [D("62.50"), D("62.50")]
    assert len({p.user_id for p in prizes}) == 2
    assert all(p.status == "credited" for p in prizes)
    assert balances(prizes[0].user).winnings == D("62.50")
    assert Ticket.objects.filter(draw=draw, status="winner").count() == 2
    assert Ticket.objects.filter(draw=draw, status="loser").count() == 8
    # Recalcul indépendant à partir des données publiées
    pools = services.drawable_pools(draw)
    assert pool in pools and len(pools) == 10
    lists_hash = engine.combined_hash([p.snapshot.sha256 for p in pools])
    seed = engine.final_seed(result.seed_secret, result.drand_randomness, lists_hash)
    assert seed == result.final_seed
    recomputed = engine.select_winners(
        seed,
        [
            {
                "key": p.key,
                "winners": p.winners_count,
                "players": [r[2] for r in engine.parse_csv(p.snapshot.csv)],
            }
            for p in pools
        ],
    )
    assert recomputed == result.winners
    assert system_account("prize_provision").balance() == D("0")
    assert check_ledger() == []


def test_fixed_prize_is_guaranteed_and_remainder_goes_to_fund(
    make_draw, make_player, fund, drand_ok
):
    draw = make_draw(
        prize_type="fixed", prize_amount=D("1000"), prize_percent=None, winners_count=3
    )
    for _ in range(3):
        services.purchase(fund(make_player()), draw, 1)
    draw = close_and_draw(draw)
    amounts = sorted(Prize.objects.filter(draw=draw).values_list("amount", flat=True))
    assert amounts == [D("333.33")] * 3
    fund_oue = LedgerAccount.objects.get(code="fund:oue")
    # 3 × 25 HTG × 25 % = 18,75 + reste d'arrondi 0,01
    assert fund_oue.balance() == D("18.76")
    contributions = system_account("operator_contributions").balance()
    assert contributions == -(D("1000") - D("37.50"))  # l'opérateur complète la provision
    assert check_ledger() == []


def test_empty_pools_have_no_winner(make_draw, drand_ok):
    draw = close_and_draw(make_draw())
    assert draw.status == "published"
    assert not Prize.objects.exists()


def test_draw_waits_for_time_and_drand(make_draw, player, fund):
    fund(player)
    draw = make_draw()
    services.purchase(player, draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    assert services.run_online_draw(draw, now=draw.draw_at - timedelta(seconds=5)).status == (
        "closed"
    )
    with mock.patch.object(drand, "fetch", side_effect=drand.DrandUnavailable("panne")):
        services.run_online_draw(draw, now=draw.draw_at + timedelta(minutes=1))
        assert Draw.objects.get(pk=draw.pk).alerted_at is None
        services.run_online_draw(draw, now=draw.draw_at + timedelta(minutes=20))
    draw.refresh_from_db()
    assert draw.status == "closed" and draw.alerted_at
    assert AuditLog.objects.filter(action="draw.drand_unavailable").count() == 1
    with pytest.raises(BusinessError):
        services.run_online_draw(Draw(status="open", draw_mode="online"))


# --- Annulation (deux administrateurs) ---------------------------------------------------------


@pytest.fixture
def admins(django_user_model):
    from django.contrib.auth.models import Group

    users = []
    for phone in ("50937900001", "50937900002"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True)
        user.groups.add(Group.objects.get(name="admin"))
        users.append(user)
    return users


def test_cancellation_requires_a_second_admin(make_draw, player, fund, admins):
    fund(player)
    draw = make_draw()
    services.purchase(player, draw, 2)
    approval = services.request_cancellation(draw, admins[0], "Incident technique")
    with pytest.raises(BusinessError) as exc:
        approvals.approve(approval, admins[0])
    assert exc.value.code == "same_approver"
    with pytest.raises(BusinessError) as exc:
        services.request_cancellation(draw, admins[0], "Encore")
    assert exc.value.code == "approval_pending"
    approvals.approve(approval, admins[1])
    draw.refresh_from_db()
    assert draw.status == "cancelled" and draw.cancellation.mode == "refund"
    assert balances(player).available == D("1000")
    assert Ticket.objects.filter(draw=draw, status="refunded").count() == 2
    assert SaleAllocation.objects.get().reversal_entry_id
    assert check_ledger() == []
    with pytest.raises(BusinessError):
        services.request_cancellation(draw, admins[0], "Déjà annulé")


def test_cancellation_carry_over_and_failures(make_draw, player, fund, admins):
    fund(player)
    draw = make_draw()
    services.purchase(player, draw, 1)
    approval = services.request_cancellation(draw, admins[0], "Report", mode="carry_over")
    with pytest.raises(BusinessError):
        approvals.approve(approval, admins[1])  # aucun tirage suivant ouvert
    approval.refresh_from_db()
    assert approval.status == "failed"
    nxt = make_draw(
        draw_at=timezone.now() + timedelta(days=7),
        sales_close_at=timezone.now() + timedelta(days=6),
    )
    approvals.approve(
        services.request_cancellation(draw, admins[0], "Report", mode="carry_over"), admins[1]
    )
    assert Ticket.objects.get(user=player).draw == nxt
    with pytest.raises(BusinessError):
        services.request_cancellation(nxt, admins[0], "x", mode="autre")
    rejected = services.request_cancellation(nxt, admins[0], "Erreur de saisie")
    approvals.reject(rejected, admins[1], "Pas d'incident")
    assert Draw.objects.get(pk=nxt.pk).status == "open"
    with pytest.raises(BusinessError):
        approvals.approve(rejected, admins[1])
    with pytest.raises(BusinessError):
        approvals.reject(rejected, admins[1], "x")


def test_approvals_guardrails(make_draw, player, admins):
    draw = make_draw()
    with pytest.raises(BusinessError):
        approvals.request_approval("inconnue", draw, requested_by=admins[0], reason="x")
    with pytest.raises(BusinessError):
        services.request_cancellation(draw, admins[0], "  ")
    with pytest.raises(BusinessError):
        services.request_cancellation(draw, player, "pas admin")
    approval = services.request_cancellation(draw, admins[0], "ok")
    with pytest.raises(BusinessError):
        approvals.approve(approval, player)
    with pytest.raises(BusinessError):
        approvals.reject(approval, player, "x")


# --- Tâches périodiques et modèles de tirage ---------------------------------------------------


def test_tick_runs_the_whole_lifecycle(make_draw, player, fund, drand_ok):
    fund(player)
    draw = make_draw(open_now=False)
    assert services.tick() == {"opened": 1, "closed": 0, "drawn": 0}
    services.purchase(player, Draw.objects.get(pk=draw.pk), 1)
    later = timezone.now() + timedelta(hours=1, minutes=1)
    assert services.tick(later)["closed"] == 1
    assert services.tick(timezone.now() + timedelta(hours=3))["drawn"] == 1
    assert Draw.objects.get(pk=draw.pk).status == "published"


def test_tick_isolates_failures(make_draw):
    make_draw(open_now=False)
    with mock.patch.object(services, "open_sales", side_effect=RuntimeError("x")):
        assert services.tick()["opened"] == 0


def test_template_generation_respects_dst(db):
    from datetime import datetime, time

    template = DrawTemplate.objects.create(
        name="Hebdo",
        weekday=6,
        draw_time=time(18, 0),
        ticket_price=D("25"),
        prize_type="percent",
        prize_percent=D("50"),
        is_active=True,
        open_days_before=6,
    )
    tz = ZoneInfo("America/Port-au-Prince")
    before = datetime(2027, 3, 4, 12, 0, tzinfo=tz)  # passage à l'heure d'été le 14 mars 2027
    created = services.generate_from_template(template, now=before)
    assert [d.draw_at.astimezone(ZoneInfo("UTC")).hour for d in created] == [23, 22]
    assert all(d.draw_at.astimezone(tz).hour == 18 for d in created)
    assert created[0].sales_close_at == created[0].draw_at - timedelta(minutes=60)
    assert services.generate_from_template(template, now=before) == []  # pas de doublon
    from apps.draws.tasks import generate_upcoming_draws

    assert generate_upcoming_draws() >= 0


def test_expire_declared_prizes(make_draw, make_player, fund):
    draw = make_draw()
    player = fund(make_player())
    services.purchase(player, draw, 1)
    ticket = Ticket.objects.get(user=player)
    pool = ticket.pool
    from apps.prizes.services import award_pool

    [prize] = award_pool(draw, pool, [ticket], D("500"), credit=False)
    assert prize.status == "declared"
    assert expire_unclaimed() == 0
    Prize.objects.filter(pk=prize.pk).update(claim_deadline=timezone.now() - timedelta(days=1))
    from apps.prizes.tasks import expire_unclaimed_prizes

    assert expire_unclaimed_prizes() == 1
    prize.refresh_from_db()
    assert prize.status == "expired"
    assert LedgerAccount.objects.get(code="fund:oue").balance() >= D("500")
    assert check_ledger() == []


def test_order_and_pool_strings(make_draw, player, fund):
    fund(player)
    draw = make_draw()
    order, _deposit = services.purchase(player, draw, 1)
    assert str(order).startswith("ORD-") and "Ouest" in str(order.pool)
    assert str(DrawPool.objects.filter(key="OUE").first()).endswith("Ouest")
    assert Order.objects.count() == 1
