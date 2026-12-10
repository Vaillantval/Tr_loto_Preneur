import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.wallet.models import LedgerEntry


class Sponsor(models.Model):
    class Level(models.TextChoices):
        PARTNER = "partner", _("Partenaire")
        BRONZE = "bronze", _("Bronze")
        SILVER = "silver", _("Argent")
        GOLD = "gold", _("Or")
        PLATINUM = "platinum", _("Platine")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(_("nom"), max_length=150)
    logo = models.ImageField(_("logo"), upload_to="sponsors/", blank=True)
    website = models.URLField(_("site web"), blank=True)
    description = models.TextField(_("présentation"), blank=True)
    level = models.CharField(
        _("niveau de partenariat"), max_length=10, choices=Level.choices, default=Level.PARTNER
    )
    is_public = models.BooleanField(_("visible sur le site"), default=True)
    users = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="sponsors",
        verbose_name=_("comptes ayant accès au portail"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    LEVEL_ORDER = ["platinum", "gold", "silver", "bronze", "partner"]

    class Meta:
        ordering = ["name"]
        verbose_name = _("sponsor")
        verbose_name_plural = _("sponsors")

    def __str__(self):
        return self.name


class SponsorContribution(models.Model):
    """Versement d'un sponsor au Fonds (reçu par virement ou chèque sur le compte bancaire)."""

    sponsor = models.ForeignKey(Sponsor, on_delete=models.PROTECT, related_name="contributions")
    amount = models.DecimalField(_("montant (HTG)"), max_digits=14, decimal_places=2)
    department = models.ForeignKey(
        "core.Department",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("département affecté"),
        help_text=_("Vide = Fonds national."),
    )
    fund_call = models.ForeignKey(
        "fund.FundCall",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sponsor_contributions",
        verbose_name=_("appel à projets soutenu"),
    )
    received_at = models.DateField(_("reçu le"))
    bank_reference = models.CharField(_("référence bancaire"), max_length=100)
    note = models.CharField(_("note"), max_length=255, blank=True)
    entry = models.OneToOneField(LedgerEntry, on_delete=models.PROTECT, related_name="+")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = _("contribution de sponsor")
        verbose_name_plural = _("contributions de sponsors")

    def __str__(self):
        return f"{self.sponsor} — {self.amount} HTG"
