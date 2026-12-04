from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings

from .models import KYCDocument, KYCProfile, KYCReview

REQUIRED_DOCUMENTS = {
    1: {KYCDocument.Kind.ID_FRONT, KYCDocument.Kind.ID_BACK},
    2: {KYCDocument.Kind.ID_FRONT, KYCDocument.Kind.ID_BACK, KYCDocument.Kind.SELFIE},
}


def get_profile(user) -> KYCProfile:
    profile, _created = KYCProfile.objects.get_or_create(user=user)
    return profile


def current_level(user) -> int:
    profile = KYCProfile.objects.filter(user=user).only("level").first()
    return profile.level if profile else 0


def can_withdraw(user) -> bool:
    """Le joueur atteint-il le niveau KYC exigé pour retirer ?"""
    required = PlatformSettings.load().kyc_level_required_for_withdrawal
    return current_level(user) >= required


@transaction.atomic
def submit(user, *, level, id_type, id_number, documents: dict):
    """Soumet une demande de niveau 1 ou 2 avec les pièces requises."""
    if level not in REQUIRED_DOCUMENTS:
        raise BusinessError("invalid_level", _("Niveau KYC invalide."))
    missing = REQUIRED_DOCUMENTS[level] - set(documents)
    if missing:
        raise BusinessError(
            "documents_missing", _("Pièces manquantes."), details={"missing": sorted(missing)}
        )
    profile = KYCProfile.objects.select_for_update().get_or_create(user=user)[0]
    if profile.status == KYCProfile.Status.PENDING:
        raise BusinessError("kyc_pending", _("Une demande est déjà en cours d'examen."))
    for kind, file in documents.items():
        KYCDocument.objects.create(profile=profile, kind=kind, file=file)
    profile.requested_level = level
    profile.id_type = id_type
    profile.id_number_last4 = id_number[-4:]
    profile.status = KYCProfile.Status.PENDING
    profile.submitted_at = timezone.now()
    profile.save()
    record("kyc.submitted", obj=profile, actor=user, after={"level": level})
    return profile


@transaction.atomic
def review(profile: KYCProfile, reviewer, decision, reason=""):
    if profile.status != KYCProfile.Status.PENDING:
        raise BusinessError("kyc_not_pending", _("Aucune demande en attente."))
    if reviewer == profile.user:
        raise BusinessError("self_review", _("Impossible d'examiner sa propre demande."))
    if decision == KYCReview.Decision.REJECTED and not reason:
        raise BusinessError("reason_required", _("Un motif est obligatoire en cas de refus."))
    KYCReview.objects.create(
        profile=profile,
        reviewer=reviewer,
        level=profile.requested_level,
        decision=decision,
        reason=reason,
    )
    before = {"level": profile.level, "status": profile.status}
    if decision == KYCReview.Decision.APPROVED:
        profile.level = max(profile.level, profile.requested_level)
        profile.status = KYCProfile.Status.APPROVED
    else:
        profile.status = KYCProfile.Status.REJECTED
    profile.save(update_fields=["level", "status", "updated_at"])
    record(
        f"kyc.{decision}",
        obj=profile,
        actor=reviewer,
        before=before,
        after={"level": profile.level, "status": profile.status},
        reason=reason,
    )
    return profile
