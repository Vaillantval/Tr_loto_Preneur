from django.db import models
from django.utils.translation import gettext_lazy as _


class AdminAlert(models.Model):
    class Level(models.TextChoices):
        WARNING = "warning", _("Avertissement")
        CRITICAL = "critical", _("Critique")

    code = models.CharField(_("code"), max_length=50, db_index=True)
    level = models.CharField(_("niveau"), max_length=10, choices=Level.choices)
    title = models.CharField(_("titre"), max_length=200)
    message = models.TextField(_("message"))
    context = models.JSONField(_("contexte"), default=dict, blank=True)
    notified = models.BooleanField(_("administrateurs prévenus"), default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    resolved_at = models.DateTimeField(_("résolue le"), null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("alerte d'exploitation")
        verbose_name_plural = _("alertes d'exploitation")

    def __str__(self):
        return f"{self.get_level_display()} — {self.title}"


class BackupRecord(models.Model):
    class Status(models.TextChoices):
        SUCCEEDED = "succeeded", _("Réussie")
        FAILED = "failed", _("Échouée")
        PURGED = "purged", _("Supprimée (rétention)")

    name = models.CharField(_("fichier"), max_length=255)
    size = models.BigIntegerField(_("taille (octets)"), default=0)
    sha256 = models.CharField(_("empreinte SHA-256"), max_length=64, blank=True)
    status = models.CharField(_("statut"), max_length=10, choices=Status.choices)
    error = models.TextField(_("erreur"), blank=True)
    duration_seconds = models.FloatField(_("durée (s)"), default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("sauvegarde de la base")
        verbose_name_plural = _("sauvegardes de la base")

    def __str__(self):
        return self.name
