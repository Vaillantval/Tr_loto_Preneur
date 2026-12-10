"""Sauvegardes PostgreSQL et contrôles d'exploitation."""

import hashlib
import logging
import os
import subprocess
import tempfile
import time
from datetime import timedelta

from django.conf import settings
from django.core.files import File
from django.core.files.storage import storages
from django.db import connection
from django.utils import timezone

from .alerts import raise_alert
from .models import AdminAlert, BackupRecord

logger = logging.getLogger(__name__)
DUMP_TIMEOUT = 30 * 60


def _pg_dump_command(path: str) -> tuple[list[str], dict]:
    db = settings.DATABASES["default"]
    command = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-privileges",
        "--file",
        path,
        "--dbname",
        db["NAME"],
    ]
    if db.get("HOST"):
        command += ["--host", db["HOST"]]
    if db.get("PORT"):
        command += ["--port", str(db["PORT"])]
    if db.get("USER"):
        command += ["--username", db["USER"]]
    # Le mot de passe passe par l'environnement, jamais par la ligne de commande.
    env = {**os.environ, "PGPASSWORD": db.get("PASSWORD") or ""}
    return command, env


def backup_database(now=None) -> BackupRecord:
    """`pg_dump` compressé vers le stockage des sauvegardes (R2 en production)."""
    now = now or timezone.now()
    local = timezone.localtime(now)
    name = (
        f"backups/{local:%Y/%m}/{settings.DATABASES['default']['NAME']}-{local:%Y%m%d-%H%M%S}.dump"
    )
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "db.dump")
        command, env = _pg_dump_command(path)
        try:
            subprocess.run(command, env=env, check=True, capture_output=True, timeout=DUMP_TIMEOUT)  # noqa: S603
            digest = hashlib.sha256()
            with open(path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            size = os.path.getsize(path)
            with open(path, "rb") as handle:
                stored = storages["backups"].save(name, File(handle))
        except (OSError, subprocess.SubprocessError) as exc:
            detail = getattr(exc, "stderr", b"") or b""
            error = f"{exc} {detail.decode(errors='replace')}".strip()[:2000]
            record = BackupRecord.objects.create(
                name=name,
                status=BackupRecord.Status.FAILED,
                error=error,
                duration_seconds=time.monotonic() - started,
            )
            raise_alert("backup_failed", "Sauvegarde de la base échouée", error)
            return record
    return BackupRecord.objects.create(
        name=stored,
        size=size,
        sha256=digest.hexdigest(),
        status=BackupRecord.Status.SUCCEEDED,
        duration_seconds=time.monotonic() - started,
    )


def purge_backups(now=None) -> int:
    """Rétention : supprime les sauvegardes plus anciennes que BACKUP_RETENTION_DAYS."""
    limit = (now or timezone.now()) - timedelta(days=settings.BACKUP_RETENTION_DAYS)
    count = 0
    storage = storages["backups"]
    for backup in BackupRecord.objects.filter(
        status=BackupRecord.Status.SUCCEEDED, created_at__lt=limit
    ):
        try:
            storage.delete(backup.name)
        except OSError:
            logger.warning("Sauvegarde %s introuvable au moment de la purge", backup.name)
        backup.status = BackupRecord.Status.PURGED
        backup.save(update_fields=["status"])
        count += 1
    return count


def check_overdue_draws(now=None, grace_minutes=15) -> list[str]:
    """Tirages qui auraient dû être publiés : drand injoignable, worker arrêté, décision
    sur seuil en attente…"""
    from django.db.models import Q

    from apps.draws.models import Draw, DrawMode

    now = now or timezone.now()
    active = [
        Draw.Status.OPEN,
        Draw.Status.CLOSED,
        Draw.Status.DECISION_REQUIRED,
        Draw.Status.DRAWING,
        Draw.Status.PENDING_VALIDATION,
    ]
    # En ligne : publication attendue quelques minutes après l'heure ; physique : la saisie
    # des résultats et leur validation peuvent prendre jusqu'à 24 h.
    overdue = (
        Draw.objects.filter(status__in=active)
        .filter(
            Q(draw_mode=DrawMode.ONLINE, draw_at__lt=now - timedelta(minutes=grace_minutes))
            | Q(draw_mode=DrawMode.PHYSICAL, draw_at__lt=now - timedelta(hours=24))
        )
        .order_by("draw_at")
    )
    names = [
        f"{d.name} ({d.get_status_display()}, prévu {timezone.localtime(d.draw_at):%d/%m %H:%M})"
        for d in overdue
    ]
    if names:
        raise_alert(
            "draw_overdue",
            "Tirage non exécuté à l'heure",
            "Ces tirages n'ont pas été publiés à l'heure prévue :\n" + "\n".join(names),
            context={"draws": [str(d.public_id) for d in overdue]},
        )
    return names


def check_pending_files(now=None, grace_minutes=15) -> list[str]:
    """Listes figées sans PDF : la file « files » n'est consommée par aucun worker ayant accès
    au stockage (service web sans APP_PROCESSES, volume mal monté…)."""
    from apps.draws.models import DrawSnapshot

    now = now or timezone.now()
    pending = DrawSnapshot.objects.filter(
        pdf="", created_at__lt=now - timedelta(minutes=grace_minutes)
    ).select_related("pool__draw")
    names = [f"{s.pool.draw.name} — {s.pool.key}" for s in pending]
    if names:
        raise_alert(
            "files_queue_stalled",
            "PDF des listes de billets non générés",
            "La file « files » ne semble pas traitée (vérifier APP_PROCESSES et le volume du "
            "service web). Listes en attente :\n" + "\n".join(names),
            context={"snapshots": [s.pk for s in pending]},
        )
    return names


def verify_audit_chain() -> bool:
    from apps.audit.services import verify_chain

    ok, broken = verify_chain()
    if not ok:
        raise_alert(
            "audit_chain_broken",
            "Chaîne d'audit rompue",
            f"Le journal d'audit a été altéré à partir de l'entrée n° {broken}.",
            context={"entry": broken},
        )
    return ok


def check_celery_heartbeat(age_seconds: float | None) -> None:
    """Appelée par /health/ : Celery muet = alerte envoyée sans passer par Celery."""
    raise_alert(
        "celery_silent",
        "Celery ne répond plus",
        "Aucun battement de Celery depuis "
        + ("le démarrage." if age_seconds is None else f"{int(age_seconds)} s.")
        + " Tirages, retraits et notifications sont arrêtés.",
        level=AdminAlert.Level.CRITICAL,
        celery_down=True,
    )


def database_is_postgres() -> bool:
    return connection.vendor == "postgresql"
