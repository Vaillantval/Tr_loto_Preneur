"""Fonds LotoPreneur : éligibilité, candidatures, notation, sélection et décaissements
(validés par deux administrateurs), suivi et Histoires."""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from apps.accounting.services import fund_account
from apps.audit.approvals import register, request_approval
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import Text, htg, notify

from .models import (
    Application,
    ApplicationDocument,
    Disbursement,
    EligibilityRule,
    EvaluatorDeclaration,
    ExcludedPerson,
    FollowUpPhoto,
    FundCall,
    ProjectFollowUp,
    Score,
    Story,
)

EDITABLE = {Application.Status.DRAFT}
SCORABLE = {Application.Status.ELIGIBLE, Application.Status.SCORED}
FUNDED_STATES = {
    Application.Status.SELECTED,
    Application.Status.FUNDED,
    Application.Status.FOLLOW_UP,
    Application.Status.CLOSED,
}


# --- Appels à projets ----


def create_default_rules(call: FundCall):
    for kind in EligibilityRule.Kind.values:
        EligibilityRule.objects.get_or_create(call=call, kind=kind)


def publish_call(call: FundCall, user):
    if not call.grid.criteria.exists():
        raise BusinessError("grid_empty", _("La grille de notation n'a aucun critère."))
    if call.closes_at <= call.opens_at:
        raise BusinessError("invalid_dates", _("La clôture doit suivre l'ouverture."))
    create_default_rules(call)
    call.is_published = True
    call.save(update_fields=["is_published"])
    record("fund.call_published", obj=call, actor=user)
    return call


# --- Éligibilité ----


def check_eligibility(application: Application) -> list[dict]:
    """Retourne la liste des conditions non remplies (vide = éligible)."""
    from apps.kyc.services import current_level

    call, applicant = application.call, application.applicant
    failures = []

    def fail(rule, message):
        failures.append(
            {"rule": rule.kind, "label": str(rule.get_kind_display()), "message": str(message)}
        )

    for rule in call.rules.filter(is_active=True):
        kind = rule.kind
        if kind == EligibilityRule.Kind.MIN_AGE:
            minimum = int(rule.param("min_age"))
            if applicant.age is None or applicant.age < minimum:
                fail(rule, _("Avoir au moins %(age)s ans.") % {"age": minimum})
        elif kind == EligibilityRule.Kind.VERIFIED_ACCOUNT:
            level = int(rule.param("min_kyc_level") or 0)
            verified = applicant.phone_verified_at is not None or current_level(applicant) > 0
            if not verified or current_level(applicant) < level:
                fail(rule, _("Compte vérifié requis (téléphone ou pièce d'identité)."))
        elif kind == EligibilityRule.Kind.RESIDENCE:
            allowed = set(call.departments.values_list("pk", flat=True))
            if applicant.department_id != application.department_id or (
                allowed and application.department_id not in allowed
            ):
                fail(
                    rule,
                    _(
                        "Le projet doit être dans votre département de résidence, "
                        "couvert par l'appel."
                    ),
                )
        elif kind == EligibilityRule.Kind.SECTOR:
            if call.sectors and application.sector not in call.sectors:
                fail(rule, _("Secteur non couvert par cet appel."))
        elif kind == EligibilityRule.Kind.COOLDOWN:
            months = int(rule.param("months"))
            since = timezone.now() - timedelta(days=30 * months)
            previous = Application.objects.filter(
                applicant=applicant, status__in=FUNDED_STATES, decided_at__gte=since
            ).exclude(pk=application.pk)
            if previous.exists():
                fail(
                    rule,
                    _("Déjà financé au cours des %(months)s derniers mois.") % {"months": months},
                )
        elif kind == EligibilityRule.Kind.MAX_AMOUNT:
            if not 0 < application.amount_requested <= call.max_amount_per_project:
                fail(
                    rule,
                    _("Le montant demandé doit être compris entre 1 et %(max)s HTG.")
                    % {"max": call.max_amount_per_project},
                )
        elif kind == EligibilityRule.Kind.STAFF_EXCLUSION:
            if (
                applicant.is_staff
                or ExcludedPerson.objects.filter(phone_number=applicant.phone_number).exists()
            ):
                fail(
                    rule, _("Le personnel de l'opérateur et ses proches ne peuvent pas candidater.")
                )
        elif kind == EligibilityRule.Kind.MINIMUM_FILE:
            minimum = int(rule.param("min_description"))
            uploaded = set(application.documents.values_list("kind", flat=True))
            missing_docs = [d for d in call.required_documents if d not in uploaded]
            if (
                len(application.description.strip()) < minimum
                or application.budget_total <= 0
                or not application.use_of_funds.strip()
                or missing_docs
            ):
                fail(
                    rule,
                    _(
                        "Dossier incomplet : description (%(min)s caractères minimum), "
                        "budget, utilisation des fonds et pièces demandées."
                    )
                    % {"min": minimum},
                )
    return failures


# --- Candidatures ----


def start_application(call: FundCall, applicant, **fields) -> Application:
    if not call.is_open:
        raise BusinessError("call_closed", _("Cet appel à projets n'est pas ouvert."))
    if Application.objects.filter(call=call, applicant=applicant).exists():
        raise BusinessError(
            "already_applied", _("Vous avez déjà une candidature pour cet appel."), 409
        )
    fields.setdefault("department", applicant.department)
    if fields["department"] is None:
        raise BusinessError("department_required", _("Choisissez le département du projet."))
    return Application.objects.create(call=call, applicant=applicant, **fields)


def update_application(application: Application, **fields) -> Application:
    if application.status not in EDITABLE:
        raise BusinessError(
            "not_editable", _("Une candidature soumise ne peut plus être modifiée.")
        )
    for name, value in fields.items():
        setattr(application, name, value)
    application.save()
    return application


def add_document(application: Application, kind, file) -> ApplicationDocument:
    if application.status not in EDITABLE:
        raise BusinessError(
            "not_editable", _("Une candidature soumise ne peut plus être modifiée.")
        )
    return ApplicationDocument.objects.create(application=application, kind=kind, file=file)


def submit(application: Application) -> Application:
    if application.status not in EDITABLE:
        raise BusinessError("already_submitted", _("Cette candidature est déjà soumise."))
    if not application.call.is_open:
        raise BusinessError("call_closed", _("Cet appel à projets n'est pas ouvert."))
    failures = check_eligibility(application)
    application.eligibility_report = failures
    application.status = Application.Status.INELIGIBLE if failures else Application.Status.ELIGIBLE
    application.submitted_at = timezone.now()
    application.save()
    record(
        "fund.application_submitted",
        obj=application,
        actor=application.applicant,
        after={"eligible": not failures, "failures": [f["rule"] for f in failures]},
    )
    result = (
        Text(
            gettext_noop(
                "Certaines conditions ne sont pas remplies : consultez le détail "
                "dans l'application."
            )
        )
        if failures
        else Text(gettext_noop("Elle est éligible et passe à l'évaluation."))
    )
    notify(
        "fund.application_submitted",
        application.applicant,
        {"project": application.project_name, "result": result},
        data={"route": f"/fund/applications/{application.public_id}"},
    )
    return application


def override_eligibility(application: Application, user, *, eligible: bool, reason: str):
    """Revue manuelle par le gestionnaire du Fonds (motif obligatoire, journalisé)."""
    if not reason.strip():
        raise BusinessError("reason_required", _("Un motif est obligatoire."))
    if application.status not in {Application.Status.ELIGIBLE, Application.Status.INELIGIBLE}:
        raise BusinessError("not_reviewable", _("Cette candidature n'est plus en revue."))
    before = application.status
    application.status = Application.Status.ELIGIBLE if eligible else Application.Status.INELIGIBLE
    application.eligibility_override = reason
    application.save(update_fields=["status", "eligibility_override", "updated_at"])
    record(
        "fund.eligibility_overridden",
        obj=application,
        actor=user,
        reason=reason,
        before={"status": before},
        after={"status": application.status},
    )
    return application


# --- Notation ----


def declare(application: Application, evaluator, *, has_conflict: bool):
    declaration, created = EvaluatorDeclaration.objects.get_or_create(
        application=application, evaluator=evaluator, defaults={"has_conflict": has_conflict}
    )
    if not created and declaration.has_conflict != has_conflict:
        raise BusinessError("declaration_locked", _("La déclaration ne peut plus être modifiée."))
    return declaration


def score(application: Application, evaluator, points: dict, comments: dict | None = None):
    """Note une candidature : {critère: points}. Exige une déclaration sans conflit."""
    if application.status not in SCORABLE:
        raise BusinessError("not_scorable", _("Cette candidature ne peut pas être notée."))
    if application.applicant_id == evaluator.pk:
        raise BusinessError("self_scoring", _("Impossible de noter sa propre candidature."))
    declaration = EvaluatorDeclaration.objects.filter(
        application=application, evaluator=evaluator
    ).first()
    if declaration is None:
        raise BusinessError(
            "declaration_required", _("Déclarez d'abord l'absence de conflit d'intérêts.")
        )
    if declaration.has_conflict:
        raise BusinessError(
            "conflict_of_interest", _("Conflit d'intérêts déclaré : notation impossible."), 403
        )
    criteria = {c.pk: c for c in application.call.grid.criteria.all()}
    if set(points) != set(criteria):
        raise BusinessError("incomplete_scores", _("Notez chaque critère de la grille."))
    with transaction.atomic():
        for criterion_id, value in points.items():
            criterion = criteria[criterion_id]
            if not 0 <= int(value) <= criterion.max_points:
                raise BusinessError(
                    "invalid_points", _("Note hors barème pour « %(c)s ».") % {"c": criterion.label}
                )
            Score.objects.update_or_create(
                application=application,
                criterion=criterion,
                evaluator=evaluator,
                defaults={"points": int(value), "comment": (comments or {}).get(criterion_id, "")},
            )
        application.total_score = compute_total(application)
        application.status = Application.Status.SCORED
        application.save(update_fields=["total_score", "status", "updated_at"])
    return application


def compute_total(application: Application) -> Decimal:
    """Moyenne des évaluateurs, pondérée par critère, ramenée sur 100."""
    criteria = list(application.call.grid.criteria.all())
    total_weight = sum((c.weight for c in criteria), Decimal("0"))
    if not total_weight:
        return Decimal("0")
    result = Decimal("0")
    for criterion in criteria:
        scores = application.scores.filter(criterion=criterion)
        if not scores.exists():
            continue
        average = Decimal(sum(s.points for s in scores)) / scores.count()
        result += average / criterion.max_points * criterion.weight
    return (result / total_weight * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)


def ranking(call: FundCall):
    return call.applications.filter(status=Application.Status.SCORED).order_by(
        "-total_score", "submitted_at"
    )


# --- Sélection (double validation) ----


def propose_selection(application: Application, user, *, amount, tranches: list, reason=""):
    """Propose un financement en tranches ; exécuté après validation d'un second admin."""
    amount = Decimal(amount)
    tranches = [Decimal(t) for t in tranches]
    if application.status != Application.Status.SCORED:
        raise BusinessError("not_scored", _("Seule une candidature notée peut être retenue."))
    if not tranches or sum(tranches) != amount or any(t <= 0 for t in tranches):
        raise BusinessError(
            "invalid_tranches", _("La somme des tranches doit être égale au montant accordé.")
        )
    call = application.call
    if amount > call.max_amount_per_project:
        raise BusinessError("above_cap", _("Montant supérieur au plafond par projet."))
    committed = call.applications.filter(
        status__in=FUNDED_STATES | {Application.Status.SELECTION_PENDING}
    ).exclude(pk=application.pk).aggregate(s=Sum("amount_granted"))["s"] or Decimal("0")
    if committed + amount > call.envelope:
        raise BusinessError("envelope_exceeded", _("L'enveloppe de l'appel est dépassée."))
    approval = request_approval(
        "fund.select",
        application,
        requested_by=user,
        reason=reason or str(_("Sélection du projet")),
        payload={"amount": str(amount), "tranches": [str(t) for t in tranches]},
    )
    application.status = Application.Status.SELECTION_PENDING
    application.amount_granted = amount
    application.save(update_fields=["status", "amount_granted", "updated_at"])
    return approval


def _cancel_selection(approval, application):
    Application.objects.filter(
        pk=application.pk, status=Application.Status.SELECTION_PENDING
    ).update(status=Application.Status.SCORED, amount_granted=None)


@register("fund.select", on_reject=_cancel_selection)
def _execute_selection(approval, application):
    application = Application.objects.select_for_update().get(pk=application.pk)
    if application.status != Application.Status.SELECTION_PENDING:
        raise BusinessError("not_pending", _("Cette sélection n'est plus en attente."))
    for number, value in enumerate(approval.payload["tranches"], start=1):
        Disbursement.objects.create(application=application, tranche=number, amount=Decimal(value))
    application.status = Application.Status.SELECTED
    application.decided_at = timezone.now()
    application.save(update_fields=["status", "decided_at", "updated_at"])
    notify(
        "fund.application_selected",
        application.applicant,
        {"project": application.project_name, "amount": htg(application.amount_granted)},
        data={"route": f"/fund/applications/{application.public_id}"},
    )


def reject_application(application: Application, user, reason: str):
    if application.status not in {
        Application.Status.ELIGIBLE,
        Application.Status.SCORED,
        Application.Status.INELIGIBLE,
    }:
        raise BusinessError("not_rejectable", _("Cette candidature ne peut plus être refusée."))
    application.status = Application.Status.REJECTED
    application.decided_at = timezone.now()
    application.save(update_fields=["status", "decided_at", "updated_at"])
    record("fund.application_rejected", obj=application, actor=user, reason=reason)
    notify(
        "fund.application_rejected",
        application.applicant,
        {"project": application.project_name},
        data={"route": f"/fund/applications/{application.public_id}"},
    )
    return application


# --- Décaissements (double validation, retrait PlopPlop) ----


def request_disbursement(
    disbursement: Disbursement, user, *, method, recipient=None, justification=""
):
    if disbursement.status not in {Disbursement.Status.PLANNED, Disbursement.Status.FAILED}:
        raise BusinessError("not_planned", _("Cette tranche n'est pas à décaisser."))
    previous = disbursement.application.disbursements.filter(tranche__lt=disbursement.tranche)
    if previous.exclude(status=Disbursement.Status.PAID).exists():
        raise BusinessError("previous_tranche", _("La tranche précédente n'est pas versée."))
    if disbursement.tranche > 1 and not justification.strip():
        raise BusinessError(
            "justification_required", _("Justifiez l'usage de la tranche précédente.")
        )
    disbursement.method = method
    disbursement.recipient = recipient or disbursement.application.applicant.phone_number
    disbursement.justification = justification
    disbursement.approval = request_approval(
        "fund.disburse",
        disbursement,
        requested_by=user,
        reason=justification or str(_("Première tranche")),
        payload={
            "amount": str(disbursement.amount),
            "method": method,
            "recipient": disbursement.recipient,
        },
    )
    disbursement.status = Disbursement.Status.PENDING
    disbursement.save()
    return disbursement.approval


def _cancel_disbursement(approval, disbursement):
    Disbursement.objects.filter(pk=disbursement.pk, status=Disbursement.Status.PENDING).update(
        status=Disbursement.Status.PLANNED, approval=None
    )


@register("fund.disburse", on_reject=_cancel_disbursement)
def _execute_disbursement(approval, disbursement):
    from apps.payments.services import create_payout_withdrawal

    disbursement = Disbursement.objects.select_for_update().get(pk=disbursement.pk)
    application = disbursement.application
    withdrawal = create_payout_withdrawal(
        fund_account(application.department.code),
        application.applicant,
        disbursement.amount,
        disbursement.method,
        disbursement.recipient,
        metadata={"application": str(application.public_id), "tranche": disbursement.tranche},
    )
    disbursement.withdrawal = withdrawal
    disbursement.status = Disbursement.Status.SENDING
    disbursement.save(update_fields=["withdrawal", "status"])


def on_payout_completed(withdrawal):
    """Appelé par les paiements quand le retrait d'une tranche aboutit ou échoue."""
    disbursement = Disbursement.objects.filter(withdrawal=withdrawal).first()
    if disbursement is None:
        return
    if withdrawal.status == withdrawal.Status.SUCCEEDED:
        disbursement.status = Disbursement.Status.PAID
        disbursement.paid_at = withdrawal.completed_at
        application = disbursement.application
        if application.status == Application.Status.SELECTED:
            application.status = Application.Status.FUNDED
            application.save(update_fields=["status", "updated_at"])
        notify(
            "fund.disbursement_paid",
            application.applicant,
            {
                "project": application.project_name,
                "amount": htg(disbursement.amount),
                "tranche": disbursement.tranche,
            },
            data={"route": f"/fund/applications/{application.public_id}"},
        )
    else:
        disbursement.status = Disbursement.Status.FAILED
        disbursement.withdrawal = None
    disbursement.save()


# --- Suivi et Histoires ----


def add_follow_up(
    application: Application, author, *, kind, text, jobs_created=None, revenue=None, photos=()
):
    staff_kinds = {ProjectFollowUp.Kind.VISIT, ProjectFollowUp.Kind.CLOSURE}
    if kind in staff_kinds and not author.is_staff:
        raise BusinessError("forbidden", _("Réservé à l'équipe du Fonds."), 403)
    if kind == ProjectFollowUp.Kind.REPORT and author.pk != application.applicant_id:
        raise BusinessError("forbidden", _("Seul le bénéficiaire peut déposer un rapport."), 403)
    if application.status not in {Application.Status.FUNDED, Application.Status.FOLLOW_UP}:
        raise BusinessError("not_funded", _("Le suivi commence après le premier versement."))
    with transaction.atomic():
        follow_up = ProjectFollowUp.objects.create(
            application=application,
            kind=kind,
            text=text,
            jobs_created=jobs_created,
            revenue=revenue,
            author=author,
        )
        for photo in photos:
            FollowUpPhoto.objects.create(follow_up=follow_up, image=photo)
        application.status = (
            Application.Status.CLOSED
            if kind == ProjectFollowUp.Kind.CLOSURE
            else Application.Status.FOLLOW_UP
        )
        application.save(update_fields=["status", "updated_at"])
    if kind == ProjectFollowUp.Kind.CLOSURE:
        record("fund.project_closed", obj=application, actor=author)
    return follow_up


def publish_story(story: Story, user) -> Story:
    if not story.consent_file or not story.consent_date:
        raise BusinessError(
            "consent_required", _("Le consentement écrit du bénéficiaire est obligatoire.")
        )
    story.is_published = True
    story.published_at = timezone.now()
    story.save(update_fields=["is_published", "published_at"])
    record("fund.story_published", obj=story, actor=user)
    return story
