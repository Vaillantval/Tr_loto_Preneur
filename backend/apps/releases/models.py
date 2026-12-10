"""Versions de l'application mobile proposées au téléchargement (Android et iOS)."""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.uploads import validate_apk

version_validator = RegexValidator(
    r"^\d+\.\d+\.\d+$", _("Format attendu : 1.2.3 (majeure.mineure.correctif).")
)


def version_key(version: str) -> tuple[int, ...]:
    """« 1.10.0 » > « 1.9.3 » : comparaison numérique, pas alphabétique."""
    return tuple(int(part) for part in re.findall(r"\d+", version or "0")[:3])


class AppRelease(models.Model):
    class Platform(models.TextChoices):
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"

    platform = models.CharField(_("plateforme"), max_length=10, choices=Platform.choices)
    version = models.CharField(_("version"), max_length=20, validators=[version_validator])
    build_number = models.PositiveIntegerField(
        _("numéro de build"),
        default=1,
        help_text=_("versionCode Android / build iOS ; augmente à chaque version publiée."),
    )
    file = models.FileField(
        _("fichier APK"),
        upload_to="app/",
        blank=True,
        validators=[validate_apk],
        help_text=_("Android uniquement. Laisser vide si l'APK est hébergé ailleurs."),
    )
    external_url = models.URLField(
        _("lien externe"),
        blank=True,
        help_text=_(
            "Release GitHub, App Store, TestFlight… Utilisé si aucun fichier n'est déposé."
        ),
    )
    notes = models.TextField(_("nouveautés"), blank=True)
    min_os = models.CharField(
        _("système minimum"), max_length=40, blank=True, help_text=_("Ex. : Android 7.0, iOS 13")
    )
    file_size = models.PositiveBigIntegerField(_("taille (octets)"), null=True, editable=False)
    sha256 = models.CharField(_("empreinte SHA-256"), max_length=64, blank=True, editable=False)
    is_published = models.BooleanField(
        _("publiée"),
        default=False,
        help_text=_("La version publiée la plus récente est celle du lien de téléchargement."),
    )
    published_at = models.DateTimeField(_("publiée le"), null=True, blank=True, editable=False)
    download_count = models.PositiveIntegerField(_("téléchargements"), default=0, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, editable=False
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("version de l'application")
        verbose_name_plural = _("versions de l'application")
        ordering = ["platform", "-published_at", "-build_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["platform", "version", "build_number"], name="unique_app_release"
            )
        ]

    def __str__(self):
        return f"{self.get_platform_display()} {self.version} ({self.build_number})"

    def clean(self):
        if bool(self.file) == bool(self.external_url):
            raise ValidationError(
                _("Déposer un fichier APK ou indiquer un lien externe (un seul).")
            )
        if self.file and self.platform != self.Platform.ANDROID:
            raise ValidationError(
                {"file": _("Un fichier ne peut être déposé que pour Android ; pour iOS, un lien.")}
            )

    @property
    def target_url(self) -> str:
        return self.file.url if self.file else self.external_url
