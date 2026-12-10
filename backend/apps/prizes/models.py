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


def _private_storage():
    from django.core.files.storage import storages

    return storages["private"]


class PrizeCheque(models.Model):
    """Paiement par chèque d'un gain de tirage physique : émission puis remise au gagnant."""

    class Status(models.TextChoices):
        ISSUED = "issued", _("Émis, à remettre")
        HANDED_OVER = "handed_over", _("Remis au gagnant")
        VOID = "void", _("Annulé (non réclamé)")

    ID_TYPES = [
        ("cin", "CIN"),
        ("nif", "NIF"),
        ("passport", _("Passeport")),
        ("permis", _("Permis de conduire")),
    ]

    prize = models.OneToOneField(Prize, on_delete=models.PROTECT, related_name="cheque")
    bank = models.CharField(_("banque"), max_length=100)
    cheque_number = models.CharField(_("numéro du chèque"), max_length=50)
    amount = models.DecimalField(_("montant (HTG)"), max_digits=14, decimal_places=2)
    status = models.CharField(
        _("statut"), max_length=12, choices=Status.choices, default=Status.ISSUED
    )
    issued_at = models.DateTimeField(_("émis le"))
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("émis par"),
    )
    issue_entry = models.OneToOneField(LedgerEntry, on_delete=models.PROTECT, related_name="+")
    handed_over_at = models.DateTimeField(_("remis le"), null=True, blank=True)
    handed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("remis par"),
    )
    id_type = models.CharField(_("pièce présentée"), max_length=10, choices=ID_TYPES, blank=True)
    id_number_last4 = models.CharField(
        _("numéro (4 derniers caractères)"), max_length=4, blank=True
    )
    proof = models.FileField(
        _("photo ou signature de remise"),
        upload_to="cheques/",
        storage=_private_storage,
        blank=True,
    )
    settle_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = _("chèque de gain")
        verbose_name_plural = _("chèques de gains")
        constraints = [
            models.UniqueConstraint(fields=["bank", "cheque_number"], name="unique_cheque_number")
        ]

    def __str__(self):
        return f"{self.bank} n° {self.cheque_number} — {self.amount} HTG"
