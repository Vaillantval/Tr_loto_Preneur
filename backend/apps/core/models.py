"""Identité de l'opérateur (marque blanche), interrupteurs globaux, pages et référentiels."""

from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

hex_color = RegexValidator(r"^#[0-9A-Fa-f]{6}$", _("Couleur au format #RRGGBB."))


class SingletonModel(models.Model):
    """Modèle à une seule ligne (pk=1), mis en cache."""

    class Meta:
        abstract = True

    @classmethod
    def cache_key(cls):
        return f"singleton:{cls._meta.label_lower}"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.cache_key())

    def delete(self, *args, **kwargs):
        raise ValidationError(_("Cet objet de configuration ne peut pas être supprimé."))

    @classmethod
    def load(cls):
        obj = cache.get(cls.cache_key())
        if obj is None:
            obj, _created = cls.objects.get_or_create(pk=1)
            cache.set(obj.cache_key(), obj, 300)
        return obj


class SiteSettings(SingletonModel):
    """Identité de l'opérateur, éditable dans le back-office (marque blanche)."""

    name = models.CharField(_("nom commercial"), max_length=100, default="LotoPreneur")
    tagline = models.CharField(_("slogan"), max_length=200, blank=True)
    logo = models.ImageField(_("logo"), upload_to="site/", blank=True)
    logo_dark = models.ImageField(_("logo (fond sombre)"), upload_to="site/", blank=True)
    favicon = models.ImageField(_("favicon"), upload_to="site/", blank=True)
    app_icon = models.ImageField(_("icône de l'app"), upload_to="site/", blank=True)
    primary_color = models.CharField(
        _("couleur primaire"), max_length=7, default="#0B6E4F", validators=[hex_color]
    )
    secondary_color = models.CharField(
        _("couleur secondaire"), max_length=7, default="#F2A541", validators=[hex_color]
    )
    header_text = models.CharField(_("texte du header"), max_length=200, blank=True)
    footer_text = models.TextField(_("texte du footer"), blank=True)
    address = models.CharField(_("adresse"), max_length=255, blank=True)
    phone = models.CharField(_("téléphone"), max_length=30, blank=True)
    whatsapp = models.CharField(_("WhatsApp"), max_length=30, blank=True)
    email = models.EmailField(_("email"), blank=True)
    facebook_url = models.URLField(_("Facebook"), blank=True)
    instagram_url = models.URLField(_("Instagram"), blank=True)
    youtube_url = models.URLField(_("YouTube"), blank=True)
    tiktok_url = models.URLField(_("TikTok"), blank=True)
    x_url = models.URLField(_("X / Twitter"), blank=True)
    legal_entity = models.CharField(_("entité juridique"), max_length=200, blank=True)
    license_number = models.CharField(_("numéro de licence"), max_length=100, blank=True)
    app_banner_enabled = models.BooleanField(
        _("bannière « installer l'application »"),
        default=True,
        help_text=_(
            "Invite les visiteurs du site à installer l'app (versions : Application mobile)."
        ),
    )
    app_banner_text = models.CharField(
        _("texte de la bannière"),
        max_length=160,
        blank=True,
        help_text=_("Vide = texte par défaut."),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("identité du site")
        verbose_name_plural = _("identité du site")

    def __str__(self):
        return self.name


class PlatformSettings(SingletonModel):
    """Interrupteurs globaux, modifiables par le superadmin uniquement."""

    KYC_LEVELS = [
        (0, _("Niveau 0 — téléphone")),
        (1, _("Niveau 1 — pièce d'identité")),
        (2, _("Niveau 2 — selfie + validation")),
    ]

    otp_required = models.BooleanField(_("OTP exigé à l'inscription"), default=False)
    kyc_level_required_for_withdrawal = models.PositiveSmallIntegerField(
        _("niveau KYC exigé pour retirer"), choices=KYC_LEVELS, default=0
    )
    deposit_withdrawable = models.BooleanField(_("solde déposé retirable"), default=True)
    deposit_min = models.DecimalField(
        _("dépôt minimum (HTG)"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("50"),
        validators=[MinValueValidator(Decimal("20"))],
    )
    deposit_max = models.DecimalField(
        _("dépôt maximum (HTG)"), max_digits=14, decimal_places=2, default=Decimal("100000")
    )
    withdrawal_min = models.DecimalField(
        _("retrait minimum (HTG)"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("100"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    withdrawal_max = models.DecimalField(
        _("retrait maximum (HTG)"), max_digits=14, decimal_places=2, default=Decimal("50000")
    )
    withdrawal_daily_max = models.DecimalField(
        _("retraits max par jour (HTG)"), max_digits=14, decimal_places=2, default=Decimal("100000")
    )
    prize_claim_days = models.PositiveIntegerField(
        _("délai de réclamation des gains (jours)"), default=90
    )
    fund_monthly_minimum = models.DecimalField(
        _("minimum mensuel garanti du Fonds par département (HTG)"),
        max_digits=14,
        decimal_places=2,
        default=Decimal("25000"),
    )
    enabled_languages = models.JSONField(
        _("langues actives"),
        default=list,
        blank=True,
        help_text=_("Codes parmi ht, fr, en. Vide = toutes."),
    )
    enabled_payment_methods = models.JSONField(
        _("méthodes de paiement actives"),
        default=list,
        blank=True,
        help_text=_("Parmi moncash, natcash, kashpaw, carte. Vide = toutes."),
    )
    app_min_version = models.CharField(
        _("version minimale de l'app"), max_length=20, default="1.0.0"
    )
    updated_at = models.DateTimeField(auto_now=True)

    PAYMENT_METHODS = ["moncash", "natcash", "kashpaw", "carte"]
    WITHDRAWAL_METHODS = ["moncash", "natcash"]

    class Meta:
        verbose_name = _("paramètres de la plateforme")
        verbose_name_plural = _("paramètres de la plateforme")

    def __str__(self):
        return str(_("Paramètres de la plateforme"))

    def clean(self):
        super().clean()
        codes = {code for code, _name in settings.LANGUAGES}
        if any(lang not in codes for lang in self.enabled_languages):
            raise ValidationError({"enabled_languages": _("Langue inconnue.")})
        if any(m not in self.PAYMENT_METHODS for m in self.enabled_payment_methods):
            raise ValidationError({"enabled_payment_methods": _("Méthode inconnue.")})
        if self.withdrawal_min > self.withdrawal_max:
            raise ValidationError({"withdrawal_min": _("Doit être inférieur au maximum.")})

    @property
    def demo_mode(self) -> bool:
        """Le mode démo est porté par l'environnement de déploiement, pas par la base."""
        return settings.IS_DEMO_ENVIRONMENT

    @property
    def active_languages(self) -> list[str]:
        return self.enabled_languages or [code for code, _name in settings.LANGUAGES]

    @property
    def active_payment_methods(self) -> list[str]:
        return self.enabled_payment_methods or list(self.PAYMENT_METHODS)


class Department(models.Model):
    """Les 10 départements d'Haïti, chargés par migration."""

    code = models.CharField(_("code"), max_length=3, unique=True)
    name = models.CharField(_("nom"), max_length=50)
    order = models.PositiveSmallIntegerField(_("ordre"), default=0)
    is_active = models.BooleanField(_("actif"), default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("département")
        verbose_name_plural = _("départements")

    def __str__(self):
        return self.name


class Page(models.Model):
    """Page éditable traduite (À propos, CGU, Règlement…)."""

    class Kind(models.TextChoices):
        ABOUT = "about", _("À propos")
        TERMS = "terms", _("Conditions générales")
        RULES = "rules", _("Règlement du jeu")
        PRIVACY = "privacy", _("Politique de confidentialité")
        RESPONSIBLE = "responsible", _("Jeu responsable")
        FAQ = "faq", _("FAQ")
        CONTACT = "contact", _("Contact")
        OTHER = "other", _("Autre")

    VERSIONED_KINDS = {Kind.TERMS, Kind.RULES, Kind.PRIVACY}

    slug = models.SlugField(_("adresse"), max_length=80, unique=True)
    kind = models.CharField(_("type"), max_length=20, choices=Kind.choices, default=Kind.OTHER)
    title = models.CharField(_("titre"), max_length=200)
    body = models.TextField(_("contenu (Markdown)"), blank=True)
    is_published = models.BooleanField(_("publiée"), default=False)
    show_in_footer = models.BooleanField(_("lien dans le footer"), default=True)
    order = models.PositiveSmallIntegerField(_("ordre"), default=0)
    current_version = models.PositiveIntegerField(_("version en vigueur"), default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "title"]
        verbose_name = _("page")
        verbose_name_plural = _("pages")

    def __str__(self):
        return self.title

    @property
    def is_versioned(self) -> bool:
        return self.kind in self.VERSIONED_KINDS

    def publish_new_version(self, user=None) -> "PageVersion":
        """Fige le contenu actuel (toutes langues) comme nouvelle version en vigueur."""
        from modeltranslation.utils import build_localized_fieldname

        content = {
            code: {
                "title": getattr(self, build_localized_fieldname("title", code)) or "",
                "body": getattr(self, build_localized_fieldname("body", code)) or "",
            }
            for code, _name in settings.LANGUAGES
        }
        self.current_version += 1
        self.is_published = True
        self.save(update_fields=["current_version", "is_published", "updated_at"])
        return PageVersion.objects.create(
            page=self, number=self.current_version, content=content, published_by=user
        )


class PageVersion(models.Model):
    """Copie figée d'une page versionnée ; les joueurs acceptent une version précise."""

    page = models.ForeignKey(Page, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField(_("version"))
    content = models.JSONField(_("contenu par langue"))
    published_at = models.DateTimeField(_("publiée le"), default=timezone.now)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["page", "-number"]
        constraints = [
            models.UniqueConstraint(fields=["page", "number"], name="unique_page_version")
        ]
        verbose_name = _("version de page")
        verbose_name_plural = _("versions de pages")

    def __str__(self):
        return f"{self.page} v{self.number}"


class MenuLink(models.Model):
    class Location(models.TextChoices):
        HEADER = "header", _("Header")
        FOOTER = "footer", _("Footer")

    location = models.CharField(_("emplacement"), max_length=10, choices=Location.choices)
    label = models.CharField(_("libellé"), max_length=60)
    page = models.ForeignKey(
        Page, verbose_name=_("page"), on_delete=models.CASCADE, null=True, blank=True
    )
    url = models.CharField(
        _("URL"), max_length=255, blank=True, help_text=_("Utilisée si aucune page n'est choisie.")
    )
    order = models.PositiveSmallIntegerField(_("ordre"), default=0)
    is_active = models.BooleanField(_("actif"), default=True)

    class Meta:
        ordering = ["location", "order"]
        verbose_name = _("lien de menu")
        verbose_name_plural = _("liens de menu")

    def __str__(self):
        return self.label

    def clean(self):
        super().clean()
        if not self.page and not self.url:
            raise ValidationError(_("Choisissez une page ou saisissez une URL."))

    @property
    def href(self) -> str:
        if self.page_id:
            from django.urls import reverse

            return reverse("core:page", args=[self.page.slug])
        return self.url


class IdempotencyKey(models.Model):
    """Réponse mémorisée pour un en-tête `Idempotency-Key` (rejeu sans double effet, 24 h)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=100)
    endpoint = models.CharField(max_length=200)
    request_hash = models.CharField(max_length=64)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "key", "endpoint"], name="unique_idempotency_key"
            )
        ]
        verbose_name = _("clé d'idempotence")
        verbose_name_plural = _("clés d'idempotence")

    def __str__(self):
        return f"{self.endpoint} {self.key}"
