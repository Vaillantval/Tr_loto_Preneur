"""Tirages, pools (par département ou national), commandes et billets."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.wallet.models import LedgerEntry

MONEY = {"max_digits": 14, "decimal_places": 2}


class GeoMode(models.TextChoices):
    DEPARTMENTAL = "departmental", _("Départemental (un sous-tirage par département)")
    NATIONAL = "national", _("National (lieu du joueur ignoré)")


class DrawMode(models.TextChoices):
    ONLINE = "online", _("En ligne, automatique et vérifiable")
    PHYSICAL = "physical", _("Physique, en direct")


class PrizeType(models.TextChoices):
    FIXED = "fixed", _("Montant fixe")
    PERCENT = "percent", _("Pourcentage des ventes")


class DepartmentChoice(models.TextChoices):
    RESIDENCE = "residence", _("Département de résidence du joueur")
    FREE = "free", _("Au choix du joueur")


class ThresholdAction(models.TextChoices):
    MAINTAIN = "maintain", _("Maintenir le tirage")
    CARRY_OVER = "carry_over", _("Reporter les billets au tirage suivant")
    MERGE_NATIONAL = "merge_national", _("Regrouper dans un pool national")
    CANCEL_REFUND = "cancel_refund", _("Annuler et rembourser")


class DrawConfig(models.Model):
    """Paramètres communs aux modèles de tirage et aux tirages (copiés puis figés)."""

    geo_mode = models.CharField(
        _("mode géographique"), max_length=15, choices=GeoMode.choices, default=GeoMode.DEPARTMENTAL
    )
    draw_mode = models.CharField(
        _("mode de tirage"), max_length=10, choices=DrawMode.choices, default=DrawMode.ONLINE
    )
    department_choice = models.CharField(
        _("choix du département"),
        max_length=10,
        choices=DepartmentChoice.choices,
        default=DepartmentChoice.RESIDENCE,
    )
    ticket_price = models.DecimalField(
        _("prix du billet (HTG)"), **MONEY, validators=[MinValueValidator(Decimal("1"))]
    )
    prize_type = models.CharField(
        _("type de gain"), max_length=10, choices=PrizeType.choices, default=PrizeType.PERCENT
    )
    prize_amount = models.DecimalField(
        _("gain fixe par pool (HTG)"),
        **MONEY,
        null=True,
        blank=True,
        help_text=_("Par département en mode départemental, total en mode national."),
    )
    prize_percent = models.DecimalField(
        _("gain en % des ventes du pool"),
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("1")), MaxValueValidator(Decimal("90"))],
    )
    winners_count = models.PositiveSmallIntegerField(
        _("nombre de gagnants par pool"), default=1, validators=[MinValueValidator(1)]
    )
    one_prize_per_player = models.BooleanField(
        _("un seul gain par joueur et par tirage"), default=True
    )
    max_tickets_per_player = models.PositiveIntegerField(
        _("billets max par joueur"), default=20, validators=[MinValueValidator(1)]
    )
    min_tickets = models.PositiveIntegerField(_("seuil minimum de billets par pool"), default=0)
    below_threshold_action = models.CharField(
        _("action par défaut si seuil non atteint"),
        max_length=15,
        choices=ThresholdAction.choices,
        default=ThresholdAction.MAINTAIN,
    )
    location = models.CharField(_("lieu (tirage physique)"), max_length=255, blank=True)
    broadcast_url = models.URLField(_("lien de diffusion"), blank=True)
    witnesses = models.CharField(_("huissier ou témoins"), max_length=255, blank=True)
    physical_method = models.CharField(
        _("méthode du tirage physique"),
        max_length=255,
        blank=True,
        default="Boules 0 à 9 par position",
    )

    CONFIG_FIELDS = [
        "geo_mode",
        "draw_mode",
        "department_choice",
        "ticket_price",
        "prize_type",
        "prize_amount",
        "prize_percent",
        "winners_count",
        "one_prize_per_player",
        "max_tickets_per_player",
        "min_tickets",
        "below_threshold_action",
        "location",
        "broadcast_url",
        "witnesses",
        "physical_method",
    ]

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.prize_type == PrizeType.FIXED and not self.prize_amount:
            raise ValidationError({"prize_amount": _("Indiquez le montant du gain fixe.")})
        if self.prize_type == PrizeType.PERCENT and not self.prize_percent:
            raise ValidationError({"prize_percent": _("Indiquez le pourcentage des ventes.")})
        if self.draw_mode == DrawMode.PHYSICAL and not self.location:
            raise ValidationError({"location": _("Indiquez le lieu du tirage physique.")})
        if (
            self.geo_mode == GeoMode.NATIONAL
            and self.below_threshold_action == ThresholdAction.MERGE_NATIONAL
        ):
            raise ValidationError(
                {
                    "below_threshold_action": _(
                        "Le regroupement national n'a de sens qu'en mode départemental."
                    )
                }
            )


class DrawTemplate(DrawConfig):
    """Modèle de tirage récurrent (hebdomadaire) : crée automatiquement les tirages à venir."""

    WEEKDAYS = [
        (0, _("Lundi")),
        (1, _("Mardi")),
        (2, _("Mercredi")),
        (3, _("Jeudi")),
        (4, _("Vendredi")),
        (5, _("Samedi")),
        (6, _("Dimanche")),
    ]

    name = models.CharField(_("nom"), max_length=100)
    weekday = models.PositiveSmallIntegerField(_("jour du tirage"), choices=WEEKDAYS, default=6)
    draw_time = models.TimeField(_("heure du tirage (Port-au-Prince)"))
    close_minutes_before = models.PositiveIntegerField(
        _("clôture des ventes (minutes avant le tirage)"), default=60
    )
    open_days_before = models.PositiveIntegerField(
        _("ouverture des ventes (jours avant le tirage)"), default=6
    )
    is_active = models.BooleanField(_("actif"), default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("modèle de tirage")
        verbose_name_plural = _("modèles de tirage")

    def __str__(self):
        return self.name


class Draw(DrawConfig):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Brouillon")
        SCHEDULED = "scheduled", _("Programmé")
        OPEN = "open", _("Ventes ouvertes")
        CLOSED = "closed", _("Ventes clôturées")
        DECISION_REQUIRED = "decision_required", _("Décision requise (seuil)")
        DRAWING = "drawing", _("Tirage en cours")
        PENDING_VALIDATION = "pending_validation", _("Résultats en attente de validation")
        PUBLISHED = "published", _("Résultats publiés")
        CANCELLED = "cancelled", _("Annulé")

    EDITABLE = {Status.DRAFT, Status.SCHEDULED}
    ACTIVE = {
        Status.OPEN,
        Status.CLOSED,
        Status.DECISION_REQUIRED,
        Status.DRAWING,
        Status.PENDING_VALIDATION,
    }

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(_("nom"), max_length=150)
    template = models.ForeignKey(
        DrawTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name="draws"
    )
    status = models.CharField(
        _("statut"), max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    sales_open_at = models.DateTimeField(_("ouverture des ventes"))
    sales_close_at = models.DateTimeField(_("clôture des ventes"))
    draw_at = models.DateTimeField(_("date et heure du tirage"))
    frozen_config = models.JSONField(_("configuration figée"), null=True, blank=True)
    config_hash = models.CharField(_("empreinte de la configuration"), max_length=64, blank=True)
    seed_commitment = models.CharField(_("engagement SHA-256(S)"), max_length=64, blank=True)
    drand_round = models.PositiveBigIntegerField(_("round drand annoncé"), null=True, blank=True)
    pool_order = models.JSONField(_("ordre de traitement des pools"), default=list, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(_("publié le"), null=True, blank=True)
    alerted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-draw_at"]
        verbose_name = _("tirage")
        verbose_name_plural = _("tirages")
        constraints = [
            models.UniqueConstraint(fields=["template", "draw_at"], name="unique_template_draw_at")
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        dates = (self.sales_open_at, self.sales_close_at, self.draw_at)
        if all(dates) and not self.sales_open_at < self.sales_close_at <= self.draw_at:
            raise ValidationError(_("Ordre attendu : ouverture < clôture ≤ tirage."))

    @property
    def is_editable(self) -> bool:
        return self.status in self.EDITABLE

    def save(self, *args, **kwargs):
        """Règle non négociable : la configuration est figée dès l'ouverture des ventes."""
        if self.pk and self.frozen_config:
            stored = (
                Draw.objects.filter(pk=self.pk)
                .values(*self.CONFIG_FIELDS, "sales_open_at", "sales_close_at", "draw_at")
                .first()
            )
            if stored:
                changed = [f for f, v in stored.items() if getattr(self, f) != v]
                if changed:
                    raise ValidationError(
                        _("Configuration figée : %(fields)s ne peut plus être modifié.")
                        % {"fields": ", ".join(changed)}
                    )
        super().save(*args, **kwargs)

    def config(self) -> dict:
        """Configuration effective : figée après l'ouverture des ventes."""
        if self.frozen_config:
            return self.frozen_config
        from .services import config_snapshot

        return config_snapshot(self)


class DrawPool(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", _("Actif")
        BELOW_THRESHOLD = "below_threshold", _("Sous le seuil")
        CARRIED_OVER = "carried_over", _("Reporté")
        MERGED = "merged", _("Regroupé")
        CANCELLED = "cancelled", _("Annulé")
        DRAWN = "drawn", _("Tiré")

    draw = models.ForeignKey(Draw, on_delete=models.CASCADE, related_name="pools")
    department = models.ForeignKey(
        "core.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    key = models.CharField(_("clé"), max_length=10)  # code département ou NATIONAL
    status = models.CharField(
        _("statut"), max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    winners_count = models.PositiveSmallIntegerField(_("nombre de gagnants"))
    prize_amount = models.DecimalField(_("gain fixe"), **MONEY, null=True, blank=True)
    decision = models.CharField(
        _("décision (seuil)"), max_length=15, choices=ThresholdAction.choices, blank=True
    )
    ticket_count = models.PositiveIntegerField(_("billets"), default=0)
    sales_total = models.DecimalField(_("ventes"), **MONEY, default=Decimal("0"))
    prize_total = models.DecimalField(_("gains"), **MONEY, null=True, blank=True)

    class Meta:
        ordering = ["draw", "key"]
        verbose_name = _("pool")
        verbose_name_plural = _("pools")
        constraints = [models.UniqueConstraint(fields=["draw", "key"], name="unique_pool_key")]

    def __str__(self):
        return f"{self.draw} — {self.department or _('national')}"


class DrawSnapshot(models.Model):
    """Liste figée des billets d'un pool à la clôture (publiée avant le tirage)."""

    pool = models.OneToOneField(DrawPool, on_delete=models.CASCADE, related_name="snapshot")
    csv = models.TextField(_("liste canonique (CSV)"))
    sha256 = models.CharField(_("empreinte SHA-256"), max_length=64)
    pdf = models.FileField(_("liste PDF"), upload_to="draws/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("liste figée")
        verbose_name_plural = _("listes figées")

    def __str__(self):
        return f"{self.pool} — {self.sha256[:12]}"


class DrawResult(models.Model):
    draw = models.OneToOneField(Draw, on_delete=models.CASCADE, related_name="result")
    seed_secret = models.CharField(_("graine secrète S"), max_length=64)
    lists_hash = models.CharField(_("empreinte combinée des listes"), max_length=64, blank=True)
    drand_randomness = models.CharField(_("valeur drand"), max_length=64, blank=True)
    drand_signature = models.TextField(_("signature drand"), blank=True)
    final_seed = models.CharField(_("graine finale"), max_length=64, blank=True)
    winners = models.JSONField(_("numéros gagnants par pool"), default=dict, blank=True)
    computed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("résultat de tirage")
        verbose_name_plural = _("résultats de tirage")

    def __str__(self):
        return f"Résultat {self.draw}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", _("En attente de paiement")
        PAID = "paid", _("Payée")
        FAILED = "failed", _("Échouée")
        REFUNDED = "refunded", _("Remboursée")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    reference = models.CharField(_("référence"), max_length=50, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    draw = models.ForeignKey(Draw, on_delete=models.PROTECT, related_name="orders")
    pool = models.ForeignKey(DrawPool, on_delete=models.PROTECT, related_name="orders")
    quantity = models.PositiveIntegerField(_("quantité"))
    unit_price = models.DecimalField(_("prix unitaire"), **MONEY)
    amount = models.DecimalField(_("montant"), **MONEY)
    status = models.CharField(
        _("statut"),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING_PAYMENT,
        db_index=True,
    )
    failure_reason = models.CharField(_("motif"), max_length=255, blank=True)
    purchase_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    refund_entry = models.OneToOneField(
        LedgerEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("commande de billets")
        verbose_name_plural = _("commandes de billets")

    def __str__(self):
        return self.reference


class Ticket(models.Model):
    class Status(models.TextChoices):
        VALID = "valid", _("Valide")
        WINNER = "winner", _("Gagnant")
        LOSER = "loser", _("Non gagnant")
        REFUNDED = "refunded", _("Remboursé")

    code = models.CharField(_("code"), max_length=40, unique=True)
    draw = models.ForeignKey(Draw, on_delete=models.PROTECT, related_name="tickets")
    pool = models.ForeignKey(DrawPool, on_delete=models.PROTECT, related_name="tickets")
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="tickets")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tickets"
    )
    price = models.DecimalField(_("prix"), **MONEY)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.VALID, db_index=True
    )
    order_number = models.PositiveIntegerField(_("numéro d'ordre"), null=True, blank=True)
    carried_from = models.ForeignKey(
        Draw,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("reporté depuis"),
    )
    paid_at = models.DateTimeField(_("payé le"))

    class Meta:
        ordering = ["pool", "order_number", "paid_at"]
        verbose_name = _("billet")
        verbose_name_plural = _("billets")
        constraints = [
            models.UniqueConstraint(fields=["pool", "order_number"], name="unique_order_number")
        ]

    def __str__(self):
        return self.code


class DrawCancellation(models.Model):
    class Mode(models.TextChoices):
        REFUND = "refund", _("Remboursement au LotoWallet")
        CARRY_OVER = "carry_over", _("Report au tirage suivant")

    draw = models.OneToOneField(Draw, on_delete=models.PROTECT, related_name="cancellation")
    reason = models.TextField(_("motif"))
    mode = models.CharField(_("billets"), max_length=10, choices=Mode.choices)
    approval = models.ForeignKey("audit.Approval", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("annulation de tirage")
        verbose_name_plural = _("annulations de tirage")

    def __str__(self):
        return f"Annulation {self.draw}"


def _private_storage():
    from django.core.files.storage import storages

    return storages["private"]


class PhysicalDrawRecord(models.Model):
    """Saisie d'un tirage physique : numéros tirés dans l'ordre (y compris écartés), PV, vidéo.

    Saisi par un administrateur, validé par un second (`audit.Approval`) avant publication.
    """

    draw = models.OneToOneField(Draw, on_delete=models.CASCADE, related_name="physical_record")
    drawn_numbers = models.JSONField(
        _("numéros tirés"),
        default=dict,
        help_text=_("Par pool : liste ordonnée de {number, accepted, reason}."),
    )
    winners = models.JSONField(_("numéros gagnants retenus"), default=dict)
    pv_file = models.FileField(_("procès-verbal signé"), upload_to="pv/", storage=_private_storage)
    pv_public = models.FileField(_("procès-verbal publié"), upload_to="pv/", blank=True)
    video_url = models.URLField(_("lien de la vidéo"), blank=True)
    video_file = models.FileField(_("fichier vidéo"), upload_to="videos/", blank=True)
    notes = models.TextField(_("observations"), blank=True)
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("saisi par"),
    )
    entered_at = models.DateTimeField(_("saisi le"), auto_now=True)
    approval = models.ForeignKey(
        "audit.Approval", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    validated_at = models.DateTimeField(_("validé le"), null=True, blank=True)

    class Meta:
        verbose_name = _("saisie de tirage physique")
        verbose_name_plural = _("saisies de tirages physiques")

    def __str__(self):
        return f"Tirage physique — {self.draw}"
