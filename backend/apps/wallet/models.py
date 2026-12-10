"""Registre comptable en double entrée.

Aucun solde n'est stocké : le solde d'un compte est la somme de ses lignes. Les écritures et
leurs lignes sont en ajout seul ; une correction se fait par une écriture inverse.
Toute écriture passe par `apps.wallet.services.post_entry`.
"""

import hashlib
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q, Sum
from django.utils.translation import gettext_lazy as _

ZERO = Decimal("0.00")


class AppendOnlyError(Exception):
    """Levée quand on tente de modifier ou supprimer une écriture comptable."""


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AppendOnlyError("Les écritures comptables ne peuvent pas être modifiées.")

    def delete(self):
        raise AppendOnlyError("Les écritures comptables ne peuvent pas être supprimées.")


class LedgerAccount(models.Model):
    class Kind(models.TextChoices):
        ASSET = "asset", _("Actif")
        LIABILITY = "liability", _("Passif")
        REVENUE = "revenue", _("Produit")
        EXPENSE = "expense", _("Charge")

    DEBIT_NORMAL = {Kind.ASSET, Kind.EXPENSE}

    # Comptes système (créés par migration)
    PLOPPLOP_BALANCE = "plopplop_balance"  # solde marchand PlopPlop (actif)
    DRAW_SALES = "draw_sales"  # ventes de billets en attente de ventilation
    PRIZE_PROVISION = "prize_provision"  # gains à verser
    FUND = "fund"  # Fonds LotoPreneur
    TAXES = "taxes"
    OPERATIONS = "operations"  # exploitation de l'opérateur
    RESERVE = "reserve"
    OPERATOR_CONTRIBUTIONS = "operator_contributions"  # apports (abondements, ajustements)
    CHEQUES_PAYABLE = "cheques_payable"  # chèques de gains émis, non encore remis
    BANK = "bank"  # compte bancaire de l'opérateur (sortie des chèques)
    PAYOUTS_LOCKED = "payouts_locked"  # décaissements du Fonds en cours d'envoi

    code = models.CharField(_("code"), max_length=80, unique=True)
    name = models.CharField(_("nom"), max_length=150)
    kind = models.CharField(_("nature"), max_length=10, choices=Kind.choices)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("titulaire"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_accounts",
    )
    allow_negative = models.BooleanField(_("solde négatif autorisé"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]
        verbose_name = _("compte")
        verbose_name_plural = _("comptes")

    def __str__(self):
        return f"{self.code} — {self.name}"

    @property
    def is_debit_normal(self) -> bool:
        return self.kind in self.DEBIT_NORMAL

    def balance(self) -> Decimal:
        """Solde dans le sens normal du compte (positif = sens normal)."""
        totals = self.lines.aggregate(d=Sum("debit"), c=Sum("credit"))
        debit, credit = totals["d"] or ZERO, totals["c"] or ZERO
        return debit - credit if self.is_debit_normal else credit - debit


class Wallet(models.Model):
    """LotoWallet d'un joueur : trois comptes de passif (ce que l'opérateur lui doit)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="wallet"
    )
    available = models.OneToOneField(
        LedgerAccount,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("dépôts disponibles"),
    )
    winnings = models.OneToOneField(
        LedgerAccount,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("gains disponibles"),
    )
    locked = models.OneToOneField(
        LedgerAccount,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("montants bloqués"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("LotoWallet")
        verbose_name_plural = _("LotoWallets")

    def __str__(self):
        return f"Wallet {self.user}"

    @property
    def account_ids(self) -> list[int]:
        return [self.available_id, self.winnings_id, self.locked_id]


class LedgerEntry(models.Model):
    class Kind(models.TextChoices):
        DEPOSIT = "deposit", _("Dépôt")
        PURCHASE = "purchase", _("Achat de billets")
        ALLOCATION = "allocation", _("Ventilation de vente")
        PRIZE = "prize", _("Gain")
        REFUND = "refund", _("Remboursement")
        WITHDRAWAL_LOCK = "withdrawal_lock", _("Retrait — blocage")
        WITHDRAWAL_RELEASE = "withdrawal_release", _("Retrait — déblocage")
        WITHDRAWAL_SETTLE = "withdrawal_settle", _("Retrait — règlement")
        PRIZE_EXPIRY = "prize_expiry", _("Gain expiré")
        PRIZE_CHEQUE = "prize_cheque", _("Chèque de gain")
        FUND_TOPUP = "fund_topup", _("Abondement du Fonds")
        FUND_DISBURSEMENT = "fund_disbursement", _("Décaissement du Fonds")
        ADJUSTMENT = "adjustment", _("Ajustement")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    reference = models.CharField(_("référence"), max_length=100, unique=True)
    kind = models.CharField(_("type"), max_length=30, choices=Kind.choices)
    description = models.CharField(_("libellé"), max_length=255, blank=True)
    metadata = models.JSONField(_("métadonnées"), default=dict, blank=True)
    checksum = models.CharField(max_length=64)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]
        verbose_name = _("écriture")
        verbose_name_plural = _("écritures")

    def __str__(self):
        return f"{self.reference} ({self.get_kind_display()})"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise AppendOnlyError("Les écritures comptables ne peuvent pas être modifiées.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Les écritures comptables ne peuvent pas être supprimées.")

    @staticmethod
    def compute_checksum(reference: str, lines) -> str:
        """Empreinte des lignes : toute modification ultérieure en base est détectable."""
        parts = [reference] + [
            f"{account_id}:{Decimal(debit):.2f}:{Decimal(credit):.2f}"
            for account_id, debit, credit in sorted(lines)
        ]
        return hashlib.sha256("|".join(parts).encode()).hexdigest()


class LedgerLine(models.Model):
    entry = models.ForeignKey(LedgerEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(LedgerAccount, on_delete=models.PROTECT, related_name="lines")
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        ordering = ["id"]
        verbose_name = _("ligne d'écriture")
        verbose_name_plural = _("lignes d'écriture")
        indexes = [models.Index(fields=["account", "id"])]
        constraints = [
            models.CheckConstraint(
                condition=(Q(debit__gt=0, credit=0) | Q(debit=0, credit__gt=0)),
                name="ledgerline_one_side_positive",
            )
        ]

    def __str__(self):
        side = f"D {self.debit}" if self.debit else f"C {self.credit}"
        return f"{self.account.code} {side}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise AppendOnlyError("Les écritures comptables ne peuvent pas être modifiées.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Les écritures comptables ne peuvent pas être supprimées.")
