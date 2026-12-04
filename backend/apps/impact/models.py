from django.db import models
from django.utils.translation import gettext_lazy as _


class ImpactSnapshot(models.Model):
    """Indicateurs publics calculés chaque nuit, sans aucune donnée personnelle."""

    computed_at = models.DateTimeField(auto_now_add=True, db_index=True)
    data = models.JSONField(_("indicateurs"))

    class Meta:
        ordering = ["-computed_at"]
        get_latest_by = "computed_at"
        verbose_name = _("instantané d'impact")
        verbose_name_plural = _("instantanés d'impact")

    def __str__(self):
        return f"Impact au {self.computed_at:%Y-%m-%d %H:%M}"


class TransparencyReport(models.Model):
    """Rapport mensuel de transparence (PDF public) : ventes, ventilation, versements."""

    month = models.DateField(_("mois"), unique=True)
    data = models.JSONField(_("chiffres"))
    pdf = models.FileField(_("rapport PDF"), upload_to="transparence/")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-month"]
        verbose_name = _("rapport de transparence")
        verbose_name_plural = _("rapports de transparence")

    def __str__(self):
        return f"Rapport {self.month:%m/%Y}"
