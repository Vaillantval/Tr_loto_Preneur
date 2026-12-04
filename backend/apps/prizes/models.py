import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.wallet.models import LedgerEntry


class Prize(models.Model):
    class Status(models.TextChoices):
        DECLARED = "declared", _("Déclaré")
        CREDITED = "credited", _("Crédité au LotoWallet")
        CHEQUE_ISSUED = "cheque_issued", _("Chèque émis")
        PAID = "paid", _("Chèque remis")
        EXPIRED = "expired", _("Expiré (versé au Fonds)")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    ticket = models.OneToOneField("draws.Ticket", on_delete=models.PROTECT, related_name="prize")
    draw = models.ForeignKey("draws.Draw", on_delete=models.PROTECT, related_name="prizes")
    pool = models.ForeignKey("draws.DrawPool", on_delete=models.PROTECT, related_name="prizes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="prizes"
    )
    rank = models.PositiveSmallIntegerField(_("rang du tirage"))
    amount = models.DecimalField(_("montant (HTG)"), max_digits=14, decimal_places=2)
    status = models.CharField(
        _("statut"), max_length=15, choices=Status.choices, default=Status.DECLARED, db_index=True
    )
    ledger_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    claim_deadline = models.DateTimeField(_("date limite de réclamation"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "rank"]
        verbose_name = _("gain")
        verbose_name_plural = _("gains")

    def __str__(self):
        return f"{self.ticket} — {self.amount} HTG"
