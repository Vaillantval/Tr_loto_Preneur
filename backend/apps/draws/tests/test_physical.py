from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.audit import approvals
from apps.audit.models import Approval, AuditLog
from apps.core.exceptions import BusinessError
from apps.core.models import Department
from apps.draws import engine, physical, services
from apps.draws.models import Draw, PhysicalDrawRecord, Ticket
from apps.prizes import services as prizes
from apps.prizes.models import Prize, PrizeCheque
from apps.wallet.models import LedgerAccount
from apps.wallet.services import balances, check_ledger, system_account

pytestmark = pytest.mark.django_db
D = Decimal


def pv(name="pv.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 proces-verbal", content_type="application/pdf")


@pytest.fixture
def admins(django_user_model):
    users = []
    for phone in ("50937800001", "50937800002"):
        user = django_user_model.objects.create_user(phone, "x", is_staff=True)
        user.groups.add(Group.objects.get(name="admin"))
        users.append(user)
    return users


@pytest.fixture
def physical_draw(make_draw, make_player, fund):
    """Tirage physique départemental clôturé : 5 billets à l'Ouest, 2 au Nord."""
    draw = make_draw(
        draw_mode="physical",
        location="Hôtel de ville, Port-au-Prince",
        witnesses="Me Jean, huissier",
        prize_type="fixed",
        prize_amount=D("10000"),
        prize_percent=None,
        winners_count=2,
    )
    west = [fund(make_player()) for _ in range(3)]
    services.purchase(west[0], draw, 3)
    services.purchase(west[1], draw, 1)
    services.purchase(west[2], draw, 1)
    north = fund(make_player(department=Department.objects.get(code="NRD")))
    services.purchase(north, draw, 2)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now(), draw_at=timezone.now())
    draw = services.close_sales(Draw.objects.get(pk=draw.pk))
    assert draw.status == "closed"
    return draw


def owners(draw, key):
    pool = draw.pools.get(key=key)
    return [row[2] for row in engine.parse_csv(pool.snapshot.csv)]


def test_tick_never_draws_a_physical_draw(physical_draw):
    services.tick(timezone.now() + timedelta(days=1))
    assert Draw.objects.get(pk=physical_draw.pk).status == "closed"


def test_pool_guide(physical_draw):
    guide = {g["key"]: g for g in physical.pool_guide(physical_draw)}
    assert guide["OUE"]["tickets"] == 5 and guide["OUE"]["digits"] == 1
    assert guide["NRD"]["tickets"] == 2 and guide["ART"]["digits"] == 0


def test_numbers_are_checked_like_the_online_engine(physical_draw):
    west = owners(physical_draw, "OUE")  # billets 1-3 au même joueur
    assert west[0] == west[1] == west[2]
    details, winners = physical.evaluate_numbers(
        physical_draw, {"OUE": [0, 9, 2, 2, 3, 4], "NRD": [1, 2]}
    )
    reasons = [(r["number"], r["reason"]) for r in details["OUE"]]
    assert reasons == [
        (0, "zero"),
        (9, "above_max"),
        (2, ""),
        (2, "duplicate"),
        (3, "player_already_won"),
        (4, ""),
    ]
    assert winners["OUE"] == [2, 4]
    # un seul joueur au Nord : un seul gain possible, le numéro suivant est superflu
    assert winners["NRD"] == [1] and details["NRD"][1]["reason"] == "extra"


def test_missing_numbers_are_reported(physical_draw):
    with pytest.raises(BusinessError) as exc:
        physical.evaluate_numbers(physical_draw, {"OUE": [2], "NRD": [1]})
    assert exc.value.code == "numbers_missing" and exc.value.details["pool"] == "OUE"
    assert physical.parse_numbers("12, 7 ;31") == [12, 7, 31]
    with pytest.raises(BusinessError):
        physical.parse_numbers("12, sept")


def test_submit_guards(physical_draw, admins, make_draw):
    good = {"OUE": [2, 4], "NRD": [1]}
    with pytest.raises(BusinessError) as exc:
        physical.submit_results(physical_draw, admins[0], good, pv_file=None)
    assert exc.value.code == "pv_required"
    with pytest.raises(BusinessError) as exc:
        physical.submit_results(
            physical_draw,
            admins[0],
            good,
            pv_file=pv(),
            now=physical_draw.draw_at - timedelta(minutes=1),
        )
    assert exc.value.code == "too_early"
    online = make_draw()
    with pytest.raises(BusinessError) as exc:
        physical.submit_results(online, admins[0], good, pv_file=pv())
    assert exc.value.code == "not_physical"
    open_physical = make_draw(draw_mode="physical", location="Cap-Haïtien")
    with pytest.raises(BusinessError) as exc:
        physical.submit_results(open_physical, admins[0], good, pv_file=pv())
    assert exc.value.code == "not_ready"


def test_two_admins_publish_and_prizes_are_declared(physical_draw, admins, client):
    record = physical.submit_results(
        physical_draw,
        admins[0],
        {"OUE": [2, 4], "NRD": [1]},
        pv_file=pv(),
        video_url="https://youtu.be/abc",
        notes="RAS",
    )
    physical_draw.refresh_from_db()
    assert physical_draw.status == "pending_validation"
    assert record.pv_file.name.startswith("pv/") and not record.pv_public
    # Rien de public avant la validation
    page = client.get(f"/tirages/{physical_draw.public_id}/").content.decode()
    assert "Procès-verbal" not in page
    with pytest.raises(BusinessError) as exc:
        physical.submit_results(physical_draw, admins[0], {"OUE": [2, 4], "NRD": [1]}, pv_file=pv())
    assert exc.value.code == "approval_pending"
    with pytest.raises(BusinessError):
        approvals.approve(record.approval, admins[0])

    approvals.approve(record.approval, admins[1])
    physical_draw.refresh_from_db()
    assert physical_draw.status == "published"
    record.refresh_from_db()
    assert record.validated_at and record.pv_public
    prizes_list = list(Prize.objects.filter(draw=physical_draw).order_by("pool__key", "rank"))
    assert [(p.pool.key, p.amount, p.status) for p in prizes_list] == [
        ("NRD", D("10000.00"), "declared"),
        ("OUE", D("5000.00"), "declared"),
        ("OUE", D("5000.00"), "declared"),
    ]
    assert all(balances(p.user).winnings == 0 for p in prizes_list)  # pas de crédit wallet
    assert Ticket.objects.filter(draw=physical_draw, status="winner").count() == 3
    assert AuditLog.objects.filter(action="draw.physical_results_entered").exists()

    page = client.get(f"/tirages/{physical_draw.public_id}/").content.decode()
    assert "Procès-verbal" in page and "youtu.be/abc" in page
    proof = client.get(f"/api/v1/draws/{physical_draw.public_id}/proof/").json()
    assert proof["draw_mode"] == "physical" and proof["winners"]["OUE"] == [2, 4]
    assert proof["pv"].startswith("http://testserver/") and proof["video_url"]
    assert [r["accepted"] for r in proof["drawn_numbers"]["OUE"]] == [True, True]
    assert check_ledger() == []


def test_rejected_results_can_be_entered_again(physical_draw, admins):
    first = physical.submit_results(
        physical_draw, admins[0], {"OUE": [2, 4], "NRD": [1]}, pv_file=pv()
    )
    approvals.reject(first.approval, admins[1], "Le PV ne correspond pas à la vidéo")
    second = physical.submit_results(
        physical_draw, admins[0], {"OUE": [5, 1], "NRD": [2]}, pv_file=pv("pv2.pdf")
    )
    assert PhysicalDrawRecord.objects.count() == 1 and second.winners["OUE"] == [5, 1]
    # L'ancienne demande ne peut plus publier de résultats périmés
    stale = Approval.objects.create(
        action=physical.ACTION,
        object_type="draws.Draw",
        object_id=str(physical_draw.pk),
        reason="vieux",
        requested_by=admins[0],
    )
    with pytest.raises(BusinessError):
        approvals.approve(stale, admins[1])
    approvals.approve(second.approval, admins[1])
    assert Draw.objects.get(pk=physical_draw.pk).status == "published"


def _publish(draw, admins):
    record = physical.submit_results(draw, admins[0], {"OUE": [2, 4], "NRD": [1]}, pv_file=pv())
    approvals.approve(record.approval, admins[1])
    return Prize.objects.filter(draw=draw).order_by("pool__key", "rank")


def test_cheque_cycle(physical_draw, admins):
    prize = _publish(physical_draw, admins).first()
    with pytest.raises(BusinessError):
        prizes.issue_cheque(prize, admins[0], bank=" ", cheque_number="1")
    cheque = prizes.issue_cheque(prize, admins[0], bank="Unibank", cheque_number="000123")
    prize.refresh_from_db()
    assert prize.status == "cheque_issued"
    assert system_account("cheques_payable").balance() == D("10000")
    with pytest.raises(BusinessError) as exc:
        prizes.issue_cheque(prize, admins[0], bank="Unibank", cheque_number="000124")
    assert exc.value.code == "prize_not_declared"
    other = Prize.objects.filter(draw=physical_draw, status="declared").first()
    with pytest.raises(BusinessError) as exc:
        prizes.issue_cheque(other, admins[0], bank="Unibank", cheque_number="000123")
    assert exc.value.code == "cheque_number_used"

    with pytest.raises(BusinessError):
        prizes.hand_over_cheque(cheque, admins[1], id_type="cin", id_number="12")
    proof = SimpleUploadedFile("signature.jpg", b"\xff\xd8\xff\xe0 img", content_type="image/jpeg")
    prizes.hand_over_cheque(cheque, admins[1], id_type="cin", id_number="001-234-5678", proof=proof)
    cheque.refresh_from_db()
    prize.refresh_from_db()
    assert cheque.status == "handed_over" and cheque.id_number_last4 == "5678"
    assert prize.status == "paid" and cheque.proof.name.startswith("cheques/")
    assert system_account("cheques_payable").balance() == D("0")
    assert system_account("bank").balance() == D("-10000")
    with pytest.raises(BusinessError):
        prizes.hand_over_cheque(cheque, admins[1], id_type="cin", id_number="001-234-5678")
    assert AuditLog.objects.filter(action="prize.cheque_handed_over").exists()
    assert check_ledger() == []


def test_unclaimed_physical_prizes_go_to_the_fund(physical_draw, admins):
    declared, issued, _third = list(_publish(physical_draw, admins))
    prizes.issue_cheque(issued, admins[0], bank="Sogebank", cheque_number="9")
    Prize.objects.filter(draw=physical_draw).update(
        claim_deadline=timezone.now() - timedelta(days=1)
    )
    assert prizes.expire_unclaimed() == 3
    assert PrizeCheque.objects.get().status == "void"
    assert system_account("cheques_payable").balance() == D("0")
    fund_total = sum(a.balance() for a in LedgerAccount.objects.filter(code__startswith="fund:"))
    assert fund_total >= D("20000")
    assert check_ledger() == []


def test_admin_results_entry_and_cheques(physical_draw, admins, client):
    client.force_login(admins[0])
    admins[0].is_superuser = True
    admins[0].save()
    url = reverse("admin:draws_draw_physical_results", args=[physical_draw.pk])
    page = client.get(url)
    assert page.status_code == 200 and "Chiffres à tirer" in page.content.decode()
    change = client.get(reverse("admin:draws_draw_change", args=[physical_draw.pk]))
    assert url in change.content.decode()

    bad = client.post(url, {"numbers_OUE": "2", "numbers_NRD": "1", "pv_file": pv()})
    assert "gagnant(s) valide(s)" in bad.content.decode()
    ok = client.post(
        url,
        {
            "numbers_OUE": "0, 2, 4",
            "numbers_NRD": "1",
            "pv_file": pv(),
            "video_url": "https://youtu.be/x",
        },
    )
    assert ok.status_code == 302
    assert "attend la validation" in client.get(url).content.decode()

    admins[1].is_superuser = True
    admins[1].save()
    client.force_login(admins[1])
    approval = Approval.objects.get(action=physical.ACTION)
    client.post(
        reverse("admin:audit_approval_changelist"),
        {"action": "approve_selected", "_selected_action": [approval.pk]},
    )
    assert Draw.objects.get(pk=physical_draw.pk).status == "published"

    prize = Prize.objects.filter(draw=physical_draw).first()
    add = client.post(
        reverse("admin:prizes_prizecheque_add"),
        {"prize": prize.pk, "bank": "BNC", "cheque_number": "555"},
    )
    assert add.status_code == 302
    cheque = PrizeCheque.objects.get()
    change_url = reverse("admin:prizes_prizecheque_change", args=[cheque.pk])
    assert client.get(change_url).status_code == 200
    client.post(change_url, {"id_type": "nif", "id_number": "123-456-789", "confirm": "on"})
    cheque.refresh_from_db()
    assert cheque.status == "handed_over" and cheque.handed_by == admins[1]
    assert client.get(change_url).status_code == 200
    dup = client.post(
        reverse("admin:prizes_prizecheque_add"),
        {"prize": prize.pk, "bank": "BNC", "cheque_number": "556"},
        follow=True,
    )
    assert dup.status_code == 200
    for name in ("prizes_prize", "draws_physicaldrawrecord"):
        assert client.get(reverse(f"admin:{name}_changelist")).status_code == 200


def test_prizes_api_shows_cheque(physical_draw, admins):
    from rest_framework.test import APIClient

    prize = _publish(physical_draw, admins).first()
    prizes.issue_cheque(prize, admins[0], bank="Unibank", cheque_number="77")
    client = APIClient()
    client.force_authenticate(prize.user)
    data = client.get("/api/v1/prizes/").json()["results"]
    assert data[0]["draw_mode"] == "physical"
    assert data[0]["cheque"]["bank"] == "Unibank" and data[0]["status"] == "cheque_issued"


def test_physical_prize_and_cheque_notifications(physical_draw, admins, send_now):
    from apps.notifications.models import Notification

    prize = _publish(physical_draw, admins).first()
    won = Notification.objects.get(user=prize.user, event="prize.won", channel="in_app")
    assert "chèque" in won.body and "pièce d'identité" in won.body
    assert Notification.objects.filter(event="draw.results", channel="in_app").exists()
    prizes.issue_cheque(prize, admins[0], bank="Unibank", cheque_number="000999")
    ready = Notification.objects.get(user=prize.user, event="prize.cheque_ready", channel="in_app")
    assert "Unibank" in ready.body and "10 000 HTG" in ready.body
