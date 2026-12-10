from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.wallet.models import LedgerEntry

PCT = {
    "max_digits": 5,
    "decimal_places": 2,
    "validators": [MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
}


class RevenueSplitRule(models.Model):
    """Répartition de chaque vente de billet. La règle en vigueur est la plus récente dont la
    date d'effet est passée ; une règle n'est jamais modifiée après sa date d'effet."""

    name = models.CharField(_("nom"), max_length=100)
    valid_from = models.DateTimeField(_("en vigueur à partir du"), default=timezone.now)
    prize_pct = models.DecimalField(_("prix (%)"), **PCT)
    fund_pct = models.DecimalField(_("Fonds LotoPreneur (%)"), **PCT)
    taxes_pct = models.DecimalField(_("taxes (%)"), **PCT)
    operations_pct = models.DecimalField(_("exploitation (%)"), **PCT)
    reserve_pct = models.DecimalField(_("réserve (%)"), **PCT)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-valid_from"]
        verbose_name = _("règle de répartition des recettes")
        verbose_name_plural = _("règles de répartition des recettes")

    def __str__(self):
        return f"{self.name} ({self.valid_from:%Y-%m-%d})"

    def clean(self):
        super().clean()
        total = (
            (self.prize_pct or 0)
            + (self.fund_pct or 0)
            + (self.taxes_pct or 0)
            + (self.operations_pct or 0)
            + (self.reserve_pct or 0)
        )
        if total != Decimal("100"):
            raise ValidationError(
                _("La somme des taux doit être égale à 100 (actuellement %(total)s).")
                % {"total": total}
            )

    @property
    def is_locked(self) -> bool:
        return self.pk is not None and self.valid_from <= timezone.now()

    @classmethod
    def current(cls, at=None) -> "RevenueSplitRule":
        rule = cls.objects.filter(valid_from__lte=at or timezone.now()).first()
        if rule is None:
            raise ValidationError(_("Aucune règle de répartition des recettes en vigueur."))
        return rule


class SaleAllocation(models.Model):
    """Ventilation d'une commande de billets (traçabilité de chaque gourde)."""

    order = models.OneToOneField("draws.Order", on_delete=models.PROTECT, related_name="allocation")
    rule = models.ForeignKey(RevenueSplitRule, on_delete=models.PROTECT, related_name="+")
    amount = models.DecimalField(_("montant ventilé"), max_digits=14, decimal_places=2)
    breakdown = models.JSONField(_("détail"))
    entry = models.OneToOneField(LedgerEntry, on_delete=models.PROTECT, related_name="+")
    reversal_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("ventilation de vente")
        verbose_name_plural = _("ventilations de ventes")

    def __str__(self):
        return f"{self.order} — {self.amount} HTG"


class FundTopUp(models.Model):
    """Abondement de fin de mois : complète le Fonds d'un département jusqu'au minimum garanti.
    Proposé automatiquement, exécuté après validation par deux administrateurs."""

    class Status(models.TextChoices):
        PROPOSED = "proposed", _("Proposé")
        PENDING = "pending", _("En attente de validation")
        EXECUTED = "executed", _("Exécuté")
        WAIVED = "waived", _("Écarté")

    class Source(models.TextChoices):
        OPERATOR = "operator", _("Opérateur")
        SPONSOR = "sponsor", _("Sponsor")

    department = models.ForeignKey(
        "core.Department", on_delete=models.PROTECT, related_name="+", verbose_name=_("département")
    )
    month = models.DateField(_("mois"), help_text=_("Premier jour du mois concerné."))
    minimum = models.DecimalField(_("minimum garanti"), max_digits=14, decimal_places=2)
    received = models.DecimalField(_("reçu sur le mois"), max_digits=14, decimal_places=2)
    amount = models.DecimalField(_("montant à compléter"), max_digits=14, decimal_places=2)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.PROPOSED
    )
    source = models.CharField(_("source"), max_length=10, choices=Source.choices, blank=True)
    sponsor = models.ForeignKey(
        "sponsors.Sponsor", on_delete=models.PROTECT, null=True, blank=True, related_name="topups"
    )
    approval = models.ForeignKey(
        "audit.Approval", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-month", "department"]
        verbose_name = _("abondement du Fonds")
        verbose_name_plural = _("abondements du Fonds")
        constraints = [
            models.UniqueConstraint(fields=["department", "month"], name="unique_topup_month")
        ]

    def __str__(self):
        return f"{self.department} {self.month:%m/%Y} — {self.amount} HTG"
