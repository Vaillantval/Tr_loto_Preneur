"""Double validation : une action sensible est demandée par un admin et exécutée seulement
quand un second admin, distinct, l'approuve.

Enregistrement d'un gestionnaire (dans le `services.py` de l'app concernée) :

    @register("draw.cancel")
    def _cancel(approval, obj): ...

Demande :  request_approval("draw.cancel", draw, requested_by=admin, reason="…", payload={…})
Décision : approve(approval, admin2)  /  reject(approval, admin2, note)
"""

from django.apps import apps as django_apps
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import BusinessError

from .models import Approval
from .services import record

_HANDLERS = {}
_REJECT_HANDLERS = {}
APPROVER_ROLES = ("admin", "superadmin")


def register(action, *, on_reject=None):
    """Enregistre l'exécution d'une action validée ; `on_reject(approval, obj)` remet l'objet
    dans son état initial si la demande est rejetée ou échoue."""

    def decorator(func):
        _HANDLERS[action] = func
        if on_reject is not None:
            _REJECT_HANDLERS[action] = on_reject
        return func

    return decorator


def _rollback_target(approval, obj):
    handler = _REJECT_HANDLERS.get(approval.action)
    if handler is not None and obj is not None:
        with transaction.atomic():
            handler(approval, obj)


def _can_decide(user) -> bool:
    return (
        user.is_active
        and user.is_staff
        and (user.is_superuser or user.groups.filter(name__in=APPROVER_ROLES).exists())
    )


def request_approval(action, obj, *, requested_by, reason, payload=None) -> Approval:
    if action not in _HANDLERS:
        raise BusinessError("unknown_action", f"Action inconnue : {action}")
    if not reason or not reason.strip():
        raise BusinessError("reason_required", _("Un motif est obligatoire."))
    if not _can_decide(requested_by):
        raise BusinessError("forbidden", _("Action réservée aux administrateurs."), 403)
    if Approval.objects.filter(
        action=action,
        object_type=obj._meta.label,
        object_id=str(obj.pk),
        status=Approval.Status.PENDING,
    ).exists():
        raise BusinessError(
            "approval_pending", _("Une demande identique attend déjà une validation."), 409
        )
    approval = Approval.objects.create(
        action=action,
        object_type=obj._meta.label,
        object_id=str(obj.pk),
        object_repr=str(obj)[:255],
        payload=payload or {},
        reason=reason,
        requested_by=requested_by,
    )
    record(
        "approval.requested",
        obj=obj,
        actor=requested_by,
        reason=reason,
        after={"action": action, "approval": approval.pk, "payload": payload or {}},
    )
    return approval


def _target(approval):
    model = django_apps.get_model(approval.object_type)
    return model.objects.get(pk=approval.object_id)


def approve(approval: Approval, user, note="") -> Approval:
    if approval.status != Approval.Status.PENDING:
        raise BusinessError("approval_closed", _("Cette demande a déjà été traitée."))
    if user.pk == approval.requested_by_id:
        raise BusinessError(
            "same_approver", _("La validation doit être faite par un autre administrateur."), 403
        )
    if not _can_decide(user):
        raise BusinessError("forbidden", _("Action réservée aux administrateurs."), 403)
    obj = _target(approval)
    try:
        with transaction.atomic():
            _HANDLERS[approval.action](approval, obj)
            approval.status = Approval.Status.APPROVED
            approval.decided_by = user
            approval.decided_at = timezone.now()
            approval.decision_note = note
            approval.save()
            record(
                "approval.approved",
                obj=obj,
                actor=user,
                reason=approval.reason,
                after={
                    "action": approval.action,
                    "approval": approval.pk,
                    "requested_by": approval.requested_by_id,
                },
            )
    except BusinessError as exc:
        Approval.objects.filter(pk=approval.pk).update(
            status=Approval.Status.FAILED,
            decided_by=user,
            decided_at=timezone.now(),
            decision_note=str(exc.message),
        )
        _rollback_target(approval, obj)
        record(
            "approval.failed",
            obj=obj,
            actor=user,
            reason=str(exc.message),
            after={"action": approval.action, "approval": approval.pk},
        )
        raise
    return approval


def reject(approval: Approval, user, note: str) -> Approval:
    if approval.status != Approval.Status.PENDING:
        raise BusinessError("approval_closed", _("Cette demande a déjà été traitée."))
    if not _can_decide(user):
        raise BusinessError("forbidden", _("Action réservée aux administrateurs."), 403)
    approval.status = Approval.Status.REJECTED
    approval.decided_by = user
    approval.decided_at = timezone.now()
    approval.decision_note = note
    approval.save()
    _rollback_target(approval, _target(approval))
    record(
        "approval.rejected",
        actor=user,
        reason=note,
        after={"action": approval.action, "approval": approval.pk},
    )
    return approval
