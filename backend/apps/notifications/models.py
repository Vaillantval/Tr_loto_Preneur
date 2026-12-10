from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from .events import CHANNELS, event_choices

CHANNEL_CHOICES = [
    ("push", _("Notification push")),
    ("email", _("Email")),
    ("sms", _("SMS")),
    ("in_app", _("Dans l'application")),
]
assert {c for c, _label in CHANNEL_CHOICES} == set(CHANNELS)


class NotificationTemplate(models.Model):
    """Texte d'un événement pour un canal, traduit (ht, fr, en).

    Variables entre accolades : `{site}`, `{amount}`, `{draw}`… (voir les gabarits fournis).
    """

    event = models.CharField(_("événement"), max_length=40, choices=event_choices())
    channel = models.CharField(_("canal"), max_length=10, choices=CHANNEL_CHOICES)
    subject = models.CharField(_("titre / objet"), max_length=200)
    body = models.TextField(_("message"))
    is_active = models.BooleanField(_("actif"), default=True)

    class Meta:
        ordering = ["event", "channel"]
        verbose_name = _("gabarit de notification")
        verbose_name_plural = _("gabarits de notification")
        constraints = [
            models.UniqueConstraint(fields=["event", "channel"], name="unique_event_channel")
        ]

    def __str__(self):
        return f"{self.event} — {self.get_channel_display()}"


class Notification(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("En attente")
        SENT = "sent", _("Envoyée")
        FAILED = "failed", _("Échouée")
        SKIPPED = "skipped", _("Non envoyée")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    event = models.CharField(_("événement"), max_length=40, db_index=True)
    channel = models.CharField(_("canal"), max_length=10, choices=CHANNEL_CHOICES)
    language = models.CharField(_("langue"), max_length=5)
    title = models.CharField(_("titre"), max_length=200)
    body = models.TextField(_("message"))
    data = models.JSONField(_("données"), default=dict, blank=True)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.PENDING
    )
    attempts = models.PositiveSmallIntegerField(_("tentatives"), default=0)
    error = models.CharField(_("erreur"), max_length=255, blank=True)
    read_at = models.DateTimeField(_("lue le"), null=True, blank=True)
    sent_at = models.DateTimeField(_("envoyée le"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "channel", "-created_at"])]
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")

    def __str__(self):
        return f"{self.event} → {self.user} ({self.channel})"


class PushToken(models.Model):
    """Identifiant d'installation Firebase (FID) d'un appareil : cible d'envoi direct."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_tokens"
    )
    token = models.CharField(_("identifiant FCM"), max_length=255, unique=True)
    platform = models.CharField(_("plateforme"), max_length=10, default="android")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("appareil (push)")
        verbose_name_plural = _("appareils (push)")

    def __str__(self):
        return f"{self.user} — {self.platform}"


class NotificationPreference(models.Model):
    """Canaux acceptés par le joueur pour les événements non critiques."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preference"
    )
    push = models.BooleanField(_("notifications push"), default=True)
    email = models.BooleanField(_("emails"), default=True)
    sms = models.BooleanField(_("SMS"), default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("préférences de notification")
        verbose_name_plural = _("préférences de notification")

    def __str__(self):
        return str(self.user)

    def allows(self, channel: str) -> bool:
        return getattr(self, channel, True) if channel != "in_app" else True
