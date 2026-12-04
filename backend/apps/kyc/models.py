"""Fondations KYC (niveaux 0 à 2). Livrées désactivées : le niveau exigé pour retirer est
`PlatformSettings.kyc_level_required_for_withdrawal` (0 par défaut)."""

import uuid

from django.conf import settings
from django.core.files.storage import storages
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


def private_storage():
    return storages["private"]


def kyc_upload_to(instance, filename):
    extension = filename.rsplit(".", 1)[-1].lower()
    return f"kyc/{instance.profile.user.public_id}/{uuid.uuid4().hex}.{extension}"


class KYCProfile(models.Model):
    class Status(models.TextChoices):
        NONE = "none", _("Aucune demande")
        PENDING = "pending", _("En revue")
        APPROVED = "approved", _("Validé")
        REJECTED = "rejected", _("Refusé")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="kyc_profile"
    )
    level = models.PositiveSmallIntegerField(_("niveau validé"), default=0)
    requested_level = models.PositiveSmallIntegerField(_("niveau demandé"), default=0)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.NONE
    )
    id_type = models.CharField(
        _("type de pièce"),
        max_length=10,
        blank=True,
        choices=[("cin", "CIN"), ("nif", "NIF"), ("passport", _("Passeport"))],
    )
    id_number_last4 = models.CharField(
        _("numéro (4 derniers caractères)"), max_length=4, blank=True
    )
    submitted_at = models.DateTimeField(_("soumis le"), null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("profil KYC")
        verbose_name_plural = _("profils KYC")

    def __str__(self):
        return f"KYC {self.user} — niveau {self.level}"


class KYCDocument(models.Model):
    class Kind(models.TextChoices):
        ID_FRONT = "id_front", _("Pièce d'identité (recto)")
        ID_BACK = "id_back", _("Pièce d'identité (verso)")
        SELFIE = "selfie", _("Selfie avec la pièce")

    profile = models.ForeignKey(KYCProfile, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(_("type"), max_length=10, choices=Kind.choices)
    file = models.FileField(
        _("fichier"),
        upload_to=kyc_upload_to,
        storage=private_storage,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "pdf"])],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = _("document KYC")
        verbose_name_plural = _("documents KYC")

    def __str__(self):
        return f"{self.get_kind_display()} — {self.profile.user}"


class KYCReview(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", _("Validé")
        REJECTED = "rejected", _("Refusé")

    profile = models.ForeignKey(KYCProfile, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    level = models.PositiveSmallIntegerField(_("niveau examiné"))
    decision = models.CharField(_("décision"), max_length=10, choices=Decision.choices)
    reason = models.TextField(_("motif"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("revue KYC")
        verbose_name_plural = _("revues KYC")

    def __str__(self):
        return f"{self.profile.user} — {self.get_decision_display()}"
