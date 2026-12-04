import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.wallet.models import LedgerEntry

WITHDRAWAL_METHOD_CHOICES = [("moncash", "MonCash"), ("natcash", "NatCash")]


class Deposit(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", _("Créé")
        PENDING = "pending", _("En attente de paiement")
        CONFIRMED = "confirmed", _("Confirmé")
        FAILED = "failed", _("Échoué")
        EXPIRED = "expired", _("Expiré")
        ANOMALY = "anomaly", _("Anomalie (à vérifier)")

    class Method(models.TextChoices):
        MONCASH = "moncash", "MonCash"
        NATCASH = "natcash", "NatCash"
        KASHPAW = "kashpaw", "KashPaw"
        CARD = "carte", _("Carte bancaire")
        ALL = "all", _("Au choix sur la page de paiement")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="deposits"
    )
    amount = models.DecimalField(_("montant (HTG)"), max_digits=14, decimal_places=2)
    method = models.CharField(_("méthode"), max_length=10, choices=Method.choices)
    reference = models.CharField(_("référence"), max_length=50, unique=True)
    gateway = models.CharField(_("prestataire"), max_length=20)
    transaction_id = models.CharField(
        _("transaction prestataire"), max_length=64, blank=True, db_index=True
    )
    provider_reference = models.CharField(_("référence MonCash/NatCash"), max_length=64, blank=True)
    payment_url = models.URLField(_("URL de paiement"), max_length=500, blank=True)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.CREATED, db_index=True
    )
    failure_reason = models.CharField(_("motif"), max_length=255, blank=True)
    ledger_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    order = models.ForeignKey(
        "draws.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deposits",
        verbose_name=_("commande liée"),
    )
    metadata = models.JSONField(default=dict, blank=True)
    last_checked_at = models.DateTimeField(_("dernière vérification"), null=True, blank=True)
    confirmed_at = models.DateTimeField(_("confirmé le"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("dépôt")
        verbose_name_plural = _("dépôts")

    def __str__(self):
        return f"{self.reference} — {self.amount} HTG ({self.get_status_display()})"

    @property
    def is_final(self) -> bool:
        return self.status in {
            self.Status.CONFIRMED,
            self.Status.FAILED,
            self.Status.EXPIRED,
            self.Status.ANOMALY,
        }


class PaymentWebhookEvent(models.Model):
    """Notification PlopPlop reçue, conservée brute (preuve et rejeu)."""

    class Status(models.TextChoices):
        RECEIVED = "received", _("Reçu")
        PROCESSED = "processed", _("Traité")
        IGNORED = "ignored", _("Ignoré")
        REJECTED = "rejected", _("Rejeté (signature invalide)")
        ERROR = "error", _("Erreur de traitement")

    event = models.CharField(_("événement"), max_length=50, blank=True)
    reference = models.CharField(_("référence"), max_length=50, blank=True, db_index=True)
    body = models.TextField(_("corps brut"))
    signature = models.CharField(_("signature"), max_length=100, blank=True)
    signature_valid = models.BooleanField(_("signature valide"), default=False)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.RECEIVED
    )
    error = models.TextField(_("erreur"), blank=True)
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = _("webhook reçu")
        verbose_name_plural = _("webhooks reçus")

    def __str__(self):
        return f"{self.event} {self.reference} ({self.get_status_display()})"


class WithdrawalFeeRule(models.Model):
    """Estimation des frais PlopPlop par méthode (à la charge du joueur)."""

    method = models.CharField(
        _("méthode"),
        max_length=10,
        unique=True,
        choices=WITHDRAWAL_METHOD_CHOICES,
    )
    rate_percent = models.DecimalField(
        _("taux (%)"), max_digits=5, decimal_places=2, default=Decimal("2.50")
    )
    fixed_fee = models.DecimalField(
        _("frais fixes (HTG)"), max_digits=14, decimal_places=2, default=Decimal("0")
    )
    min_fee = models.DecimalField(
        _("frais minimum (HTG)"), max_digits=14, decimal_places=2, default=Decimal("0")
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("règle de frais de retrait")
        verbose_name_plural = _("règles de frais de retrait")

    def __str__(self):
        return f"{self.get_method_display()} : {self.rate_percent} % + {self.fixed_fee} HTG"

    def estimate(self, amount: Decimal) -> Decimal:
        fee = amount * self.rate_percent / Decimal("100") + self.fixed_fee
        fee = fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return max(fee, self.min_fee)


class Withdrawal(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", _("En file d'attente")
        SENDING = "sending", _("Envoi en cours")
        SENT = "sent", _("Envoyé, en attente de confirmation")
        SUCCEEDED = "succeeded", _("Réussi")
        FAILED = "failed", _("Échoué")
        CANCELLED = "cancelled", _("Annulé")

    FINAL = {Status.SUCCEEDED, Status.FAILED, Status.CANCELLED}

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="withdrawals"
    )
    amount = models.DecimalField(_("montant envoyé (HTG)"), max_digits=14, decimal_places=2)
    estimated_fee = models.DecimalField(_("frais estimés"), max_digits=14, decimal_places=2)
    actual_fee = models.DecimalField(
        _("frais réels"), max_digits=14, decimal_places=2, null=True, blank=True
    )
    method = models.CharField(_("méthode"), max_length=10, choices=WITHDRAWAL_METHOD_CHOICES)
    recipient = models.CharField(_("destinataire"), max_length=11)
    reference = models.CharField(_("référence"), max_length=50, unique=True)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True
    )
    attempts = models.PositiveSmallIntegerField(_("tentatives"), default=0)
    transaction_id = models.CharField(_("transaction prestataire"), max_length=64, blank=True)
    failure_reason = models.CharField(_("motif"), max_length=255, blank=True)
    lock_entry = models.OneToOneField(LedgerEntry, on_delete=models.PROTECT, related_name="+")
    settle_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    purpose = models.CharField(
        _("objet"),
        max_length=20,
        default="player",
        help_text=_("player = retrait joueur ; fund = décaissement Fonds"),
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("retrait")
        verbose_name_plural = _("retraits")

    def __str__(self):
        return f"{self.reference} — {self.amount} HTG ({self.get_status_display()})"

    @property
    def total_locked(self) -> Decimal:
        return self.amount + self.estimated_fee


class WithdrawalAttempt(models.Model):
    withdrawal = models.ForeignKey(Withdrawal, on_delete=models.CASCADE, related_name="attempt_log")
    outcome = models.CharField(_("résultat"), max_length=20)
    error_code = models.CharField(_("code d'erreur"), max_length=50, blank=True)
    message = models.TextField(_("message"), blank=True)
    response = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("tentative de retrait")
        verbose_name_plural = _("tentatives de retrait")

    def __str__(self):
        return f"{self.withdrawal.reference} — {self.outcome}"
