"""Découpage des services Railway : les tâches qui écrivent des fichiers passent par la file
« files » ; un service sans volume (FILE_STORAGE=none) refuse toute écriture."""

import os
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.core.storage import (
    NoAccessFileSystemStorage,
    NoAccessSignedFileSystemStorage,
    StorageUnavailable,
)
from apps.draws import services, tasks
from apps.draws.models import Draw, DrawSnapshot
from apps.ops.models import AdminAlert
from apps.ops.services import check_pending_files

pytestmark = pytest.mark.django_db
BACKEND = Path(settings.BASE_DIR)


def test_file_writing_tasks_are_routed_to_the_files_queue():
    routes = settings.CELERY_TASK_ROUTES
    for task in (
        "apps.draws.tasks.render_snapshot_pdf",
        "apps.impact.tasks.build_monthly_report",
        "apps.ops.tasks.nightly_backup",
    ):
        assert routes[task] == {"queue": "files"}
    assert routes["apps.payments.tasks.withdrawal_queue_tick"] == {"queue": "withdrawals"}


def test_storage_without_volume_refuses_reads_and_writes(tmp_path):
    for storage in (
        NoAccessFileSystemStorage(location=tmp_path),
        NoAccessSignedFileSystemStorage(location=tmp_path, base_url="/private/"),
    ):
        with pytest.raises(StorageUnavailable, match="files"):
            storage.save("x.pdf", ContentFile(b"%PDF"))
        with pytest.raises(StorageUnavailable):
            storage.open("x.pdf")
        assert storage.url("a/b.pdf").startswith(storage.base_url)


@pytest.mark.parametrize(
    ("env", "queues"), [({}, "default,files"), ({"FILE_STORAGE": "none"}, "default")]
)
def test_worker_takes_files_queue_only_with_storage(tmp_path, env, queues):
    fake = tmp_path / "celery"
    fake.write_text('#!/bin/sh\necho "$@"\n')
    fake.chmod(0o755)
    result = subprocess.run(
        ["sh", "scripts/start_worker.sh"],  # noqa: S607
        cwd=BACKEND,
        env={"PATH": f"{tmp_path}:{os.environ['PATH']}", **env},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.split()[-1] == queues


def test_snapshot_pdf_rendered_by_task_and_idempotent(
    make_draw, make_player, fund, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    draw = make_draw()
    services.purchase(fund(make_player()), draw, 2)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    services.close_sales(Draw.objects.get(pk=draw.pk))  # callbacks non exécutés : pas de PDF
    snapshot = DrawSnapshot.objects.get(pool__draw=draw, pool__ticket_count=2)
    assert not snapshot.pdf
    name = tasks.render_snapshot_pdf(snapshot.pk)
    snapshot.refresh_from_db()
    assert snapshot.pdf.name == name and snapshot.pdf.read().startswith(b"%PDF")
    assert tasks.render_snapshot_pdf(snapshot.pk) == name  # rejouable sans doublon
    assert tasks.render_snapshot_pdf(999999) is None


def test_alert_when_files_queue_is_not_consumed(make_draw, make_player, fund):
    draw = make_draw()
    services.purchase(fund(make_player()), draw, 1)
    Draw.objects.filter(pk=draw.pk).update(sales_close_at=timezone.now())
    services.close_sales(Draw.objects.get(pk=draw.pk))
    assert check_pending_files() == []  # délai de grâce
    later = timezone.now() + timedelta(minutes=20)
    assert len(check_pending_files(now=later)) == draw.pools.count()
    alert = AdminAlert.objects.get(code="files_queue_stalled")
    assert "APP_PROCESSES" in alert.message
