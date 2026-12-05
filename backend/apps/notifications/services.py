"""Bus de notifications : `notify(event, user, context)` est appelé par les services métier.

Chaque notification est créée dans la transaction de l'opération qui la déclenche (annulée
avec elle) puis envoyée après validation (`on_commit`) par une tâche Celery avec réessais.
Le texte est rendu dans la langue du joueur.
"""

import logging
import re

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone, translation

from apps.core.models import SiteSettings

from . import events
from .channels import PermanentError, TransientError, get_push_sender
from .models import Notification, NotificationPreference, NotificationTemplate, PushToken

logger = logging.getLogger(__name__)
LANGUAGES = ("ht", "fr", "en")
MAX_ATTEMPTS = 5
_VARIABLE = re.compile(r"\{(\w+)\}")


def render(text: str, context: dict) -> str:
    """Remplace `{variable}` par sa valeur ; une variable inconnue reste telle quelle.

    Volontairement minimal (pas d'accès aux attributs) : les gabarits sont éditables dans
    le back-office."""
    return _VARIABLE.sub(lambda m: str(context.get(m.group(1), m.group(0))), text)


class Text:
    """Phrase traduite au moment du rendu, dans la langue du destinataire.

    `Text("Retirez votre chèque avant le %(date)s.", date="12/01")` : la chaîne est
    marquée pour l'extraction par l'appelant (`gettext_noop`)."""

    def __init__(self, message: str, **params):
        self.message = message
        self.params = params

    def __str__(self):
        text = translation.gettext(self.message)
        return text % self.params if self.params else text


def htg(value) -> str:
    """Montant affiché dans les messages : « 1 250 HTG », « 12,50 HTG »."""
    from decimal import Decimal

    value = Decimal(value).quantize(Decimal("0.01"))
    whole, cents = f"{value:,.2f}".split(".")
    text = whole.replace(",", "\u00a0") + ("" if cents == "00" else f",{cents}")
    return f"{text} HTG"


def language_of(user) -> str:
    language = getattr(user, "preferred_language", "") or settings.LANGUAGE_CODE
    return language if language in LANGUAGES else "fr"


def preferences(user) -> NotificationPreference:
    preference, _created = NotificationPreference.objects.get_or_create(user=user)
    return preference


def _channel_target(user, channel) -> bool:
    if channel == events.EMAIL:
        return bool(user.email)
    if channel == events.SMS:
        return bool(user.phone_number)
    if channel == events.PUSH:
        return PushToken.objects.filter(user=user).exists()
    return True


def notify(event: str, user, context: dict | None = None, *, data: dict | None = None):
    """Crée et programme les notifications d'un événement pour un utilisateur."""
    spec = events.EVENTS[event]
    if user is None or not user.is_active:
        return []
    language = language_of(user)
    context = {"site": SiteSettings.load().name, **(context or {})}
    prefs = preferences(user)
    templates = {
        t.channel: t for t in NotificationTemplate.objects.filter(event=event, is_active=True)
    }
    created = []
    for channel in spec.channels:
        template = templates.get(channel)
        if template is None:
            continue
        if not spec.critical and not prefs.allows(channel):
            continue
        if not _channel_target(user, channel):
            continue
        # Les valeurs traduisibles du contexte (gettext_lazy) sont rendues dans la langue
        # du joueur, comme le gabarit.
        with translation.override(language):
            title = render(template.subject, context)[:200]
            body = render(template.body, context)
        notification = Notification.objects.create(
            user=user,
            event=event,
            channel=channel,
            language=language,
            title=title,
            body=body,
            data={"event": event, **(data or {})},
            status=Notification.Status.SENT
            if channel == events.IN_APP
            else Notification.Status.PENDING,
            sent_at=timezone.now() if channel == events.IN_APP else None,
        )
        created.append(notification)
        if channel != events.IN_APP:
            after_commit(lambda pk=notification.pk: _schedule(pk))
    return created


def after_commit(fn):
    """Programme `fn` après validation de la transaction en cours (envois, annonces).

    Point d'indirection unique : les tests le remplacent par un appel immédiat."""
    transaction.on_commit(fn)


def notify_many(event: str, users, context=None, *, data=None, per_user=None):
    """Même événement pour plusieurs joueurs (`per_user(user)` complète le contexte)."""
    count = 0
    for user in users:
        extra = per_user(user) if per_user else {}
        count += len(notify(event, user, {**(context or {}), **extra}, data=data))
    return count


def _schedule(notification_id: int):
    from .tasks import deliver_notification

    deliver_notification.delay(notification_id)


def deliver(notification: Notification) -> Notification:
    """Envoie une notification en attente ; lève TransientError pour un nouvel essai."""
    if notification.status != Notification.Status.PENDING:
        return notification
    notification.attempts += 1
    try:
        _send(notification)
    except TransientError as exc:
        notification.error = str(exc)[:255]
        if notification.attempts >= MAX_ATTEMPTS:
            notification.status = Notification.Status.FAILED
            notification.save(update_fields=["attempts", "error", "status"])
            return notification
        notification.save(update_fields=["attempts", "error"])
        raise
    except PermanentError as exc:
        notification.status = Notification.Status.FAILED
        notification.error = str(exc)[:255]
        notification.save(update_fields=["attempts", "status", "error"])
        return notification
    notification.status = Notification.Status.SENT
    notification.sent_at = timezone.now()
    notification.error = ""
    notification.save(update_fields=["attempts", "status", "sent_at", "error"])
    return notification


def _send(notification: Notification):
    user = notification.user
    if notification.channel == events.PUSH:
        tokens = list(PushToken.objects.filter(user=user).values_list("token", flat=True))
        if not tokens:
            raise PermanentError("Aucun appareil enregistré.")
        result = get_push_sender().send(
            tokens,
            notification.title,
            notification.body,
            {**notification.data, "notification_id": notification.pk},
        )
        if result.invalid:
            PushToken.objects.filter(token__in=result.invalid).delete()
        if result.sent == 0:
            raise PermanentError("Aucun appareil valide.")
    elif notification.channel == events.EMAIL:
        try:
            send_mail(
                notification.title,
                notification.body,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
            )
        except (TransientError, PermanentError):
            raise
        except Exception as exc:  # noqa: BLE001 — erreurs SMTP/console : nouvel essai
            raise TransientError(str(exc)) from exc
    elif notification.channel == events.SMS:
        from apps.accounts.sms import SmsProviderError, get_sms_provider

        try:
            get_sms_provider().send_text(
                user.phone_number, f"{notification.title} — {notification.body}"
            )
        except SmsProviderError as exc:
            raise TransientError(str(exc)) from exc


# --- Appareils et lecture -------------------------------------------------------------------


def register_push_token(user, token: str, platform: str = "android") -> PushToken:
    """Un appareil appartient au dernier compte connecté dessus."""
    push_token, _created = PushToken.objects.update_or_create(
        token=token, defaults={"user": user, "platform": platform}
    )
    return push_token


def unregister_push_token(user, token: str) -> int:
    return PushToken.objects.filter(user=user, token=token).delete()[0]


def mark_read(user, notification_ids=None) -> int:
    queryset = Notification.objects.filter(user=user, channel=events.IN_APP, read_at__isnull=True)
    if notification_ids is not None:
        queryset = queryset.filter(pk__in=notification_ids)
    return queryset.update(read_at=timezone.now())
