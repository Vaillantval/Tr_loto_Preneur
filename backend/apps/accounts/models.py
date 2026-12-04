"""Utilisateur LotoPreneur : le téléphone (509XXXXXXXX) est l'identifiant.

Rôles = groupes Django (voir `roles.py`). OTP, acceptation des CGU et appareils ci-dessous.
"""

import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .phone import normalize_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone_number, password, **extra):
        if not phone_number:
            raise ValueError("Le numéro de téléphone est obligatoire.")
        user = self.model(phone_number=normalize_phone(phone_number), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, phone_number, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(phone_number, password, **extra)

    def create_superuser(self, phone_number, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Un superadmin doit avoir is_staff=True et is_superuser=True.")
        return self._create_user(phone_number, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    phone_number = models.CharField(_("téléphone"), max_length=11, unique=True)
    first_name = models.CharField(_("prénom"), max_length=100, blank=True)
    last_name = models.CharField(_("nom"), max_length=100, blank=True)
    email = models.EmailField(_("email"), blank=True)
    date_of_birth = models.DateField(_("date de naissance"), null=True, blank=True)
    department = models.ForeignKey(
        "core.Department",
        verbose_name=_("département de résidence"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="residents",
    )
    preferred_language = models.CharField(_("langue"), max_length=5, default="fr")
    phone_verified_at = models.DateTimeField(_("téléphone vérifié le"), null=True, blank=True)
    failed_login_attempts = models.PositiveSmallIntegerField(_("échecs de connexion"), default=0)
    locked_until = models.DateTimeField(_("verrouillé jusqu'au"), null=True, blank=True)
    self_excluded_until = models.DateTimeField(_("auto-exclu jusqu'au"), null=True, blank=True)
    is_active = models.BooleanField(_("actif"), default=True)
    is_staff = models.BooleanField(_("accès back-office"), default=False)
    date_joined = models.DateTimeField(_("inscrit le"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = _("utilisateur")
        verbose_name_plural = _("utilisateurs")

    def __str__(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return f"{full} ({self.masked_phone})" if full else self.masked_phone

    @property
    def masked_phone(self) -> str:
        return f"{self.phone_number[:5]}••••{self.phone_number[-2:]}"

    def clean(self):
        super().clean()
        if self.phone_number:
            self.phone_number = normalize_phone(self.phone_number)

    def has_role(self, role: str) -> bool:
        if role == "superadmin" and self.is_superuser:
            return True
        return self.groups.filter(name=role).exists()

    @property
    def is_locked(self) -> bool:
        return bool(self.locked_until and self.locked_until > timezone.now())

    @property
    def is_self_excluded(self) -> bool:
        return bool(self.self_excluded_until and self.self_excluded_until > timezone.now())

    @property
    def age(self) -> int | None:
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        born = self.date_of_birth
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


class OTPChallenge(models.Model):
    """Code envoyé par SMS (vérification du téléphone, mot de passe oublié, retrait)."""

    class Purpose(models.TextChoices):
        REGISTER = "register", _("Inscription")
        PASSWORD_RESET = "password_reset", _("Mot de passe oublié")
        WITHDRAWAL = "withdrawal", _("Retrait")

    class Status(models.TextChoices):
        PENDING = "pending", _("En attente")
        VERIFIED = "verified", _("Vérifié")
        FAILED = "failed", _("Échoué")
        EXPIRED = "expired", _("Expiré")

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="otp_challenges"
    )
    phone_number = models.CharField(_("téléphone"), max_length=11, db_index=True)
    purpose = models.CharField(_("finalité"), max_length=20, choices=Purpose.choices)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.PENDING
    )
    attempts = models.PositiveSmallIntegerField(_("tentatives"), default=0)
    provider = models.CharField(_("fournisseur"), max_length=20)
    provider_ref = models.CharField(_("référence fournisseur"), max_length=100, blank=True)
    expires_at = models.DateTimeField(_("expire le"))
    verified_at = models.DateTimeField(_("vérifié le"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("code OTP")
        verbose_name_plural = _("codes OTP")

    def __str__(self):
        return f"{self.get_purpose_display()} — {self.phone_number[:5]}••••"

    @classmethod
    def default_expiry(cls):
        from django.conf import settings

        return timezone.now() + timedelta(minutes=settings.OTP_TTL_MINUTES)

    @property
    def is_usable(self) -> bool:
        return self.status == self.Status.PENDING and self.expires_at > timezone.now()


class TermsAcceptance(models.Model):
    """Acceptation d'une version précise des CGU, du Règlement ou de la confidentialité."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="terms_acceptances")
    page_version = models.ForeignKey(
        "core.PageVersion", on_delete=models.PROTECT, related_name="acceptances"
    )
    accepted_at = models.DateTimeField(default=timezone.now)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "page_version"], name="unique_terms_acceptance")
        ]
        verbose_name = _("acceptation des conditions")
        verbose_name_plural = _("acceptations des conditions")

    def __str__(self):
        return f"{self.user} — {self.page_version}"


class Device(models.Model):
    """Appareil utilisé pour se connecter (détection multi-comptes)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="devices")
    device_id = models.CharField(_("identifiant appareil"), max_length=128, db_index=True)
    platform = models.CharField(_("plateforme"), max_length=20, blank=True)
    app_version = models.CharField(_("version de l'app"), max_length=20, blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    last_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "device_id"], name="unique_user_device")
        ]
        verbose_name = _("appareil")
        verbose_name_plural = _("appareils")

    def __str__(self):
        return f"{self.device_id[:12]} ({self.platform})"
