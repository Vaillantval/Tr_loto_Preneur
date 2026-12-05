"""Fonds LotoPreneur : appels à projets, candidatures, notation, sélection, décaissements,
suivi des projets et Histoires."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.uploads import validate_document

MONEY = {"max_digits": 14, "decimal_places": 2}


def _private_storage():
    from django.core.files.storage import storages

    return storages["private"]


class Sector(models.TextChoices):
    AGRICULTURE = "agriculture", _("Agriculture et élevage")
    AGRIFOOD = "agrifood", _("Transformation agroalimentaire")
    TRADE = "trade", _("Commerce")
    CRAFTS = "crafts", _("Artisanat")
    SERVICES = "services", _("Services")
    TECH = "tech", _("Technologie et numérique")
    TOURISM = "tourism", _("Tourisme et restauration")
    ENERGY = "energy", _("Énergie")
    EDUCATION = "education", _("Éducation et formation")
    OTHER = "other", _("Autre")


class DocumentKind(models.TextChoices):
    ID = "id", _("Pièce d'identité")
    BUSINESS_PLAN = "business_plan", _("Plan d'affaires")
    BUDGET = "budget", _("Budget détaillé")
    PHOTO = "photo", _("Photo du projet")
    OTHER = "other", _("Autre pièce")


class ScoringGrid(models.Model):
    name = models.CharField(_("nom"), max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("grille de notation")
        verbose_name_plural = _("grilles de notation")

    def __str__(self):
        return self.name


class ScoringCriterion(models.Model):
    grid = models.ForeignKey(ScoringGrid, on_delete=models.CASCADE, related_name="criteria")
    label = models.CharField(_("critère"), max_length=150)
    weight = models.DecimalField(
        _("poids"), max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    max_points = models.PositiveSmallIntegerField(_("note maximale"), default=10)
    order = models.PositiveSmallIntegerField(_("ordre"), default=0)

    class Meta:
        ordering = ["grid", "order"]
        verbose_name = _("critère de notation")
        verbose_name_plural = _("critères de notation")

    def __str__(self):
        return f"{self.label} ({self.weight})"


class FundCall(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    title = models.CharField(_("titre"), max_length=200)
    description = models.TextField(_("présentation"))
    departments = models.ManyToManyField(
        "core.Department",
        blank=True,
        related_name="+",
        verbose_name=_("départements"),
        help_text=_("Aucun = tous les départements."),
    )
    opens_at = models.DateTimeField(_("ouverture des candidatures"))
    closes_at = models.DateTimeField(_("clôture des candidatures"))
    envelope = models.DecimalField(_("enveloppe totale (HTG)"), **MONEY)
    max_amount_per_project = models.DecimalField(_("plafond par projet (HTG)"), **MONEY)
    sectors = models.JSONField(
        _("secteurs autorisés"), default=list, blank=True, help_text=_("Vide = tous les secteurs.")
    )
    required_documents = models.JSONField(_("pièces demandées"), default=list, blank=True)
    grid = models.ForeignKey(
        ScoringGrid,
        on_delete=models.PROTECT,
        related_name="calls",
        verbose_name=_("grille de notation"),
    )
    is_published = models.BooleanField(_("publié"), default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-opens_at"]
        verbose_name = _("appel à projets")
        verbose_name_plural = _("appels à projets")

    def __str__(self):
        return self.title

    @property
    def is_open(self) -> bool:
        now = timezone.now()
        return self.is_published and self.opens_at <= now < self.closes_at


class EligibilityRule(models.Model):
    class Kind(models.TextChoices):
        MIN_AGE = "min_age", _("Âge minimum")
        VERIFIED_ACCOUNT = "verified_account", _("Compte vérifié")
        RESIDENCE = "residence", _("Résidence dans un département de l'appel")
        SECTOR = "sector", _("Secteur autorisé")
        COOLDOWN = "cooldown", _("Délai de carence pour un ancien bénéficiaire")
        MAX_AMOUNT = "max_amount", _("Montant demandé sous le plafond")
        STAFF_EXCLUSION = "staff_exclusion", _("Exclusion du personnel et de leurs proches")
        MINIMUM_FILE = "minimum_file", _("Dossier minimum complet")

    DEFAULT_PARAMS = {
        Kind.MIN_AGE: {"min_age": 18},
        Kind.VERIFIED_ACCOUNT: {"min_kyc_level": 0},
        Kind.COOLDOWN: {"months": 12},
        Kind.MINIMUM_FILE: {"min_description": 200},
    }

    call = models.ForeignKey(FundCall, on_delete=models.CASCADE, related_name="rules")
    kind = models.CharField(_("condition"), max_length=20, choices=Kind.choices)
    is_active = models.BooleanField(_("active"), default=True)
    params = models.JSONField(_("paramètres"), default=dict, blank=True)

    class Meta:
        verbose_name = _("condition d'éligibilité")
        verbose_name_plural = _("conditions d'éligibilité")
        constraints = [models.UniqueConstraint(fields=["call", "kind"], name="unique_rule_kind")]

    def __str__(self):
        return self.get_kind_display()

    def param(self, name):
        return self.params.get(name, self.DEFAULT_PARAMS.get(self.kind, {}).get(name))


class ExcludedPerson(models.Model):
    """Employés de l'opérateur et leurs proches : exclus des candidatures au Fonds."""

    phone_number = models.CharField(_("téléphone"), max_length=11, unique=True)
    full_name = models.CharField(_("nom"), max_length=150)
    relation = models.CharField(_("lien avec l'opérateur"), max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("personne exclue du Fonds")
        verbose_name_plural = _("personnes exclues du Fonds")

    def __str__(self):
        return self.full_name


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Brouillon")
        SUBMITTED = "submitted", _("Soumise")
        ELIGIBLE = "eligible", _("Éligible")
        INELIGIBLE = "ineligible", _("Inéligible")
        SCORED = "scored", _("Notée")
        SELECTION_PENDING = "selection_pending", _("Sélection en attente de validation")
        SELECTED = "selected", _("Sélectionnée")
        REJECTED = "rejected", _("Non retenue")
        FUNDED = "funded", _("Financée")
        FOLLOW_UP = "follow_up", _("En suivi")
        CLOSED = "closed", _("Clôturée")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    call = models.ForeignKey(FundCall, on_delete=models.PROTECT, related_name="applications")
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="fund_applications"
    )
    department = models.ForeignKey(
        "core.Department",
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("département du projet"),
    )
    project_name = models.CharField(_("nom du projet"), max_length=200)
    sector = models.CharField(_("secteur"), max_length=20, choices=Sector.choices)
    description = models.TextField(_("description du projet"), blank=True)
    budget_total = models.DecimalField(_("budget total (HTG)"), **MONEY, default=Decimal("0"))
    amount_requested = models.DecimalField(
        _("montant demandé (HTG)"), **MONEY, default=Decimal("0")
    )
    use_of_funds = models.TextField(_("utilisation des fonds"), blank=True)
    jobs_expected = models.PositiveIntegerField(_("emplois prévus"), default=0)
    status = models.CharField(
        _("statut"), max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    eligibility_report = models.JSONField(_("rapport d'éligibilité"), default=list, blank=True)
    eligibility_override = models.TextField(_("décision manuelle d'éligibilité"), blank=True)
    total_score = models.DecimalField(
        _("note globale (/100)"), max_digits=6, decimal_places=2, null=True, blank=True
    )
    amount_granted = models.DecimalField(_("montant accordé"), **MONEY, null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("candidature")
        verbose_name_plural = _("candidatures")
        constraints = [
            models.UniqueConstraint(fields=["call", "applicant"], name="one_application_per_call")
        ]

    def __str__(self):
        return f"{self.project_name} ({self.applicant})"


class ApplicationDocument(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(_("type"), max_length=20, choices=DocumentKind.choices)
    file = models.FileField(
        _("fichier"),
        upload_to="fund/applications/",
        storage=_private_storage,
        validators=[validate_document],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("pièce de candidature")
        verbose_name_plural = _("pièces de candidature")

    def __str__(self):
        return f"{self.get_kind_display()} — {self.application}"


class EvaluatorDeclaration(models.Model):
    """Déclaration d'absence de conflit d'intérêts, obligatoire avant de noter."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="declarations"
    )
    evaluator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    has_conflict = models.BooleanField(_("conflit d'intérêts déclaré"))
    declared_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["application", "evaluator"], name="one_declaration_per_evaluator"
            )
        ]
        verbose_name = _("déclaration d'évaluateur")
        verbose_name_plural = _("déclarations d'évaluateurs")

    def __str__(self):
        return f"{self.evaluator} — {self.application}"


class Score(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="scores")
    criterion = models.ForeignKey(ScoringCriterion, on_delete=models.PROTECT, related_name="+")
    evaluator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    points = models.PositiveSmallIntegerField(_("note"))
    comment = models.CharField(_("commentaire"), max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["application", "criterion", "evaluator"], name="one_score_per_criterion"
            )
        ]
        verbose_name = _("note")
        verbose_name_plural = _("notes")

    def __str__(self):
        return f"{self.criterion.label} : {self.points}"


class Disbursement(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", _("Prévue")
        PENDING = "pending", _("En attente de validation")
        SENDING = "sending", _("Envoi en cours")
        PAID = "paid", _("Versée")
        FAILED = "failed", _("Échouée")

    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, related_name="disbursements"
    )
    tranche = models.PositiveSmallIntegerField(_("tranche"))
    amount = models.DecimalField(_("montant"), **MONEY)
    status = models.CharField(
        _("statut"), max_length=10, choices=Status.choices, default=Status.PLANNED
    )
    method = models.CharField(
        _("méthode"),
        max_length=10,
        blank=True,
        choices=[("moncash", "MonCash"), ("natcash", "NatCash")],
    )
    recipient = models.CharField(_("destinataire"), max_length=11, blank=True)
    justification = models.TextField(_("justification"), blank=True)
    approval = models.ForeignKey(
        "audit.Approval", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    withdrawal = models.OneToOneField(
        "payments.Withdrawal",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="disbursement",
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["application", "tranche"]
        verbose_name = _("tranche de décaissement")
        verbose_name_plural = _("tranches de décaissement")
        constraints = [
            models.UniqueConstraint(fields=["application", "tranche"], name="unique_tranche")
        ]

    def __str__(self):
        return f"{self.application} — tranche {self.tranche} ({self.amount} HTG)"


class ProjectFollowUp(models.Model):
    class Kind(models.TextChoices):
        REPORT = "report", _("Rapport d'étape du bénéficiaire")
        VISIT = "visit", _("Visite de suivi")
        CLOSURE = "closure", _("Clôture du projet")

    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, related_name="follow_ups"
    )
    kind = models.CharField(_("type"), max_length=10, choices=Kind.choices)
    text = models.TextField(_("compte rendu"))
    jobs_created = models.PositiveIntegerField(_("emplois créés (cumul)"), null=True, blank=True)
    revenue = models.DecimalField(
        _("chiffre d'affaires du trimestre (HTG)"), **MONEY, null=True, blank=True
    )
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("suivi de projet")
        verbose_name_plural = _("suivis de projets")

    def __str__(self):
        return f"{self.get_kind_display()} — {self.application}"


class FollowUpPhoto(models.Model):
    follow_up = models.ForeignKey(ProjectFollowUp, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(_("photo"), upload_to="fund/follow-ups/", storage=_private_storage)

    class Meta:
        verbose_name = _("photo de suivi")
        verbose_name_plural = _("photos de suivi")

    def __str__(self):
        return self.image.name


class Story(models.Model):
    """Histoire LotoPreneur : publiée uniquement avec le consentement écrit du bénéficiaire."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, null=True, blank=True, related_name="stories"
    )
    title = models.CharField(_("titre"), max_length=200)
    body = models.TextField(_("récit (Markdown)"))
    photo = models.ImageField(_("photo"), upload_to="fund/stories/", blank=True)
    consent_file = models.FileField(
        _("consentement écrit signé"),
        upload_to="fund/consents/",
        storage=_private_storage,
        validators=[validate_document],
        blank=True,
    )
    consent_date = models.DateField(_("date du consentement"), null=True, blank=True)
    is_published = models.BooleanField(_("publiée"), default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = _("Histoire LotoPreneur")
        verbose_name_plural = _("Histoires LotoPreneur")

    def __str__(self):
        return self.title
