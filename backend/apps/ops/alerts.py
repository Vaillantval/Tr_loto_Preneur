"""Alertes d'exploitation : enregistrées, journalisées, et envoyées aux administrateurs
(email + push + in-app) au plus une fois par heure et par code."""

import logging
import threading

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail

from apps.audit.services import record

from .models import AdminAlert

logger = logging.getLogger(__name__)
THROTTLE_SECONDS = 3600


def admin_users():
    return (
        get_user_model()
        .objects.filter(is_active=True, is_staff=True, groups__name__in=["admin", "superadmin"])
        .distinct()
    )


def raise_alert(
    code: str,
    title: str,
    message: str,
    *,
    level=AdminAlert.Level.CRITICAL,
    context: dict | None = None,
    celery_down: bool = False,
) -> AdminAlert | None:
    """Signale un incident. Si Celery est en cause (`celery_down`), l'email part sans
    passer par la file, dans un fil séparé pour ne pas ralentir la requête."""
    throttle_key = f"ops:alert:{code}"
    if not cache.add(throttle_key, "1", THROTTLE_SECONDS):
        return None
    alert = AdminAlert.objects.create(
        code=code, level=level, title=title, message=message, context=context or {}
    )
    logger.error("Alerte %s : %s — %s", code, title, message)
    record("ops.alert", obj=alert, after={"code": code, "title": title})
    if celery_down:
        recipients = _emails()
        threading.Thread(
            target=_send_direct, args=(alert.pk, title, message, recipients), daemon=True
        ).start()
    else:
        from apps.notifications.services import notify_many

        notify_many(
            "admin.alert",
            admin_users(),
            {"title": title, "message": message},
            data={"alert": alert.pk, "code": code},
        )
        extra = [e for e in settings.ALERT_EMAILS if e]
        if extra:
            send_mail(
                f"[{code}] {title}", message, settings.DEFAULT_FROM_EMAIL, extra, fail_silently=True
            )
        alert.notified = True
        alert.save(update_fields=["notified"])
    return alert


def _emails() -> list[str]:
    emails = [u.email for u in admin_users() if u.email]
    return sorted({*emails, *(e for e in settings.ALERT_EMAILS if e)})


def _send_direct(alert_id, title, message, recipients):
    try:
        if recipients:
            send_mail(f"[ALERTE] {title}", message, settings.DEFAULT_FROM_EMAIL, recipients)
        AdminAlert.objects.filter(pk=alert_id).update(notified=True)
    except Exception:  # noqa: BLE001 — le journal et Sentry gardent la trace
        logger.exception("Envoi direct de l'alerte %s impossible", alert_id)
