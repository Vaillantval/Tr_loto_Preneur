"""Utilisateur LotoPreneur : le téléphone (509XXXXXXXX) est l'identifiant.

Le lot 0 ne pose que le modèle utilisateur (il doit exister avant la première migration).
Le lot 1 ajoute OTP, rôles, acceptation des CGU, appareils et KYC.
"""

import uuid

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
