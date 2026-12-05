import subprocess
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.cache import cache
from django.core.files.storage import storages
from django.utils import timezone

from apps.core.tasks import HEARTBEAT_KEY
from apps.notifications.models import Notification
from apps.ops import alerts, services, tasks
from apps.ops.models import AdminAlert, BackupRecord

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def admin_user(django_user_model):
    user = django_user_model.objects.create_user(
        "50937800001", "x", is_staff=True, email="admin@lotopreneur.test"
    )
    user.groups.add(Group.objects.get(name="admin"))
    return user


# --- Alertes -----------------------------------------------------------------------------------


def test_alert_reaches_admins_once_per_hour(admin_user, send_now, settings):
    settings.ALERT_EMAILS = ["astreinte@transversal.test"]
    alert = alerts.raise_alert("ledger_mismatch", "Écart", "2 anomalies")
    assert alert.notified
    note = Notification.objects.get(user=admin_user, event="admin.alert", channel="email")
    assert note.title == "[LotoPreneur] Alerte : Écart" and note.status == "sent"
    assert {tuple(m.to) for m in mail.outbox} == {
        ("admin@lotopreneur.test",),
        ("astreinte@transversal.test",),
    }
    assert alerts.raise_alert("ledger_mismatch", "Écart", "encore") is None
    assert AdminAlert.objects.count() == 1


def test_celery_down_alert_bypasses_the_queue(admin_user):
    class Immediate:
        def __init__(self, target, args, daemon):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    with mock.patch("apps.ops.alerts.threading.Thread", Immediate):
        alert = alerts.raise_alert("celery_silent", "Celery muet", "…", celery_down=True)
    alert.refresh_from_db()
    assert alert.notified and mail.outbox[0].to == ["admin@lotopreneur.test"]
    assert not Notification.objects.exists()  # rien ne passe par Celery
    with mock.patch("apps.ops.alerts.send_mail", side_effect=OSError("smtp")):
        alerts._send_direct(alert.pk, "t", "m", ["x@test"])  # erreur journalisée, pas levée


def test_health_reports_silent_celery_and_plopplop(client, admin_user):
    stale = (timezone.now() - timedelta(minutes=30)).isoformat()
    cache.set(HEARTBEAT_KEY, stale)
    cache.set("payments:merchant-balance", "50000")
    with mock.patch("apps.ops.alerts.threading.Thread"):
        data = client.get("/health/").json()
    assert data["celery"] == "stale" and data["plopplop"] == "ok"
    assert AdminAlert.objects.get().code == "celery_silent"
    cache.set("payments:merchant-balance-low", True)
    assert client.get("/health/").json()["plopplop"] == "low_balance"


def test_overdue_draws(make_draw_for_ops, admin_user, send_now):
    late = make_draw_for_ops(minutes_ago=30)
    make_draw_for_ops(minutes_ago=5)  # encore dans le délai de grâce
    names = tasks.check_overdue_draws()
    assert names == 1
    alert = AdminAlert.objects.get(code="draw_overdue")
    assert late.name in alert.message
    assert alert.context["draws"] == [str(late.public_id)]


@pytest.fixture
def make_draw_for_ops(db):
    from apps.draws.models import Draw

    def factory(minutes_ago):
        now = timezone.now()
        return Draw.objects.create(
            name=f"Tirage -{minutes_ago} min",
            ticket_price=Decimal("25"),
            prize_type="percent",
            prize_percent=Decimal("50"),
            winners_count=1,
            sales_open_at=now - timedelta(hours=3),
            sales_close_at=now - timedelta(hours=1),
            draw_at=now - timedelta(minutes=minutes_ago),
            status=Draw.Status.CLOSED,
        )

    return factory


def test_audit_chain_verification(admin_user, send_now):
    assert tasks.verify_audit_chain() is True
    with mock.patch("apps.audit.services.verify_chain", return_value=(False, 42)):
        assert services.verify_audit_chain() is False
    assert "n° 42" in AdminAlert.objects.get(code="audit_chain_broken").message


def test_ledger_and_merchant_balance_alerts(player, send_now):
    from apps.payments import services as payments
    from apps.payments.models import Withdrawal
    from apps.wallet.services import credit_deposit
    from apps.wallet.tasks import check_ledger_task

    with mock.patch("apps.wallet.tasks.check_ledger", return_value=["écart compte X"]):
        assert check_ledger_task() == 1
    assert "écart compte X" in AdminAlert.objects.get(code="ledger_mismatch").message

    credit_deposit(player, Decimal("1000"), "DEP-OPS-1")
    with mock.patch("apps.payments.tasks.withdrawal_queue_tick.delay"):
        payments.request_withdrawal(player, Decimal("500"), "moncash", player.phone_number)
    assert Withdrawal.objects.filter(status="queued").exists()
    with mock.patch("apps.payments.gateway.FakeGateway.balance", return_value=Decimal("100")):
        payments.check_merchant_balance()
    assert AdminAlert.objects.filter(code="merchant_balance_low").exists()


# --- Sauvegardes ---------------------------------------------------------------------------------


def fake_pg_dump(command, env, check, capture_output, timeout):
    path = Path(command[command.index("--file") + 1])
    path.write_bytes(b"PGDMP-test")
    assert "PGPASSWORD" in env and "--format=custom" in command
    return subprocess.CompletedProcess(command, 0)


def test_backup_is_stored_with_its_fingerprint():
    with mock.patch("apps.ops.services.subprocess.run", side_effect=fake_pg_dump):
        assert tasks.nightly_backup() == "succeeded"
    backup = BackupRecord.objects.get()
    assert backup.size == len(b"PGDMP-test") and len(backup.sha256) == 64
    assert backup.name.startswith("backups/") and backup.name.endswith(".dump")
    assert storages["backups"].open(backup.name).read() == b"PGDMP-test"


def test_backup_failure_alerts_admins(admin_user, send_now):
    error = subprocess.CalledProcessError(1, ["pg_dump"], stderr=b"connection refused")
    with mock.patch("apps.ops.services.subprocess.run", side_effect=error):
        backup = services.backup_database()
    assert backup.status == "failed" and "connection refused" in backup.error
    assert AdminAlert.objects.get().code == "backup_failed"


def test_backup_retention():
    with mock.patch("apps.ops.services.subprocess.run", side_effect=fake_pg_dump):
        old = services.backup_database()
        recent = services.backup_database(now=timezone.now() + timedelta(seconds=1))
    BackupRecord.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
    assert services.purge_backups() == 1
    old.refresh_from_db()
    assert old.status == "purged" and not storages["backups"].exists(old.name)
    assert storages["backups"].exists(recent.name)
    BackupRecord.objects.create(
        name="backups/disparu.dump",
        status="succeeded",
    )
    BackupRecord.objects.filter(name="backups/disparu.dump").update(
        created_at=timezone.now() - timedelta(days=40)
    )
    assert services.purge_backups() == 1


def test_backup_command_and_non_postgres(capsys):
    from django.core.management import call_command

    with mock.patch("apps.ops.services.subprocess.run", side_effect=fake_pg_dump):
        call_command("backup_db")
    assert "succeeded" in capsys.readouterr().out
    with mock.patch("apps.ops.services.database_is_postgres", return_value=False):
        assert tasks.nightly_backup() is None
    assert services.database_is_postgres()


def test_admin_screens(admin_client_ops):
    alert = AdminAlert.objects.create(code="x", level="warning", title="Test", message="m")
    response = admin_client_ops.post(
        "/gestion/ops/adminalert/", {"action": "resolve", "_selected_action": [alert.pk]}
    )
    assert response.status_code == 302
    assert AdminAlert.objects.get().resolved_at is not None
    assert admin_client_ops.get("/gestion/ops/backuprecord/").status_code == 200
    assert admin_client_ops.get("/gestion/notifications/notification/").status_code == 200
    from apps.notifications.models import NotificationTemplate

    template = NotificationTemplate.objects.first()
    assert (
        admin_client_ops.get(
            f"/gestion/notifications/notificationtemplate/{template.pk}/change/"
        ).status_code
        == 200
    )


@pytest.fixture
def admin_client_ops(client, superuser):
    client.force_login(superuser)
    return client
