"""Point d'entrée unique pour écrire dans le journal d'audit.

Usage :
    from apps.audit.services import record
    record("draw.cancelled", obj=draw, before={...}, after={...}, reason="Incident technique")
"""

from django.db import transaction
from django.forms.models import model_to_dict
from django.utils import timezone

from .context import current_request
from .models import AuditChainHead, AuditLog


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def snapshot(instance, fields=None, exclude=None) -> dict:
    """Copie sérialisable des champs d'un modèle (pour `before` / `after`)."""
    data = model_to_dict(instance, fields=fields, exclude=exclude)
    for key, value in list(data.items()):
        if hasattr(value, "name") and hasattr(value, "url"):  # FieldFile
            data[key] = value.name or None
        elif isinstance(value, list):
            data[key] = [getattr(v, "pk", v) for v in value]
    return data


def diff(before: dict, after: dict) -> tuple[dict, dict]:
    """Ne garde que les clés qui ont changé."""
    keys = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    return ({k: before.get(k) for k in keys}, {k: after.get(k) for k in keys})


def record(action, *, obj=None, actor=None, before=None, after=None, reason="", request=None):
    """Ajoute une entrée chaînée au journal. Toujours appelé dans la transaction métier."""
    request = request or current_request.get()
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            actor = user

    with transaction.atomic():
        head, _ = AuditChainHead.objects.select_for_update().get_or_create(pk=1)
        entry = AuditLog(
            created_at=timezone.now(),
            actor=actor,
            actor_repr=str(actor) if actor else "système",
            action=action,
            object_type=obj._meta.label if obj is not None else "",
            object_id=str(obj.pk) if obj is not None and obj.pk is not None else "",
            object_repr=str(obj)[:255] if obj is not None else "",
            before=before,
            after=after,
            reason=reason,
            ip_address=_client_ip(request) if request is not None else None,
            user_agent=(
                request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""
            ),
            prev_hash=head.last_hash,
        )
        entry.hash = entry.compute_hash()
        entry.save()
        head.last_hash = entry.hash
        head.save(update_fields=["last_hash"])
    return entry


def verify_chain() -> tuple[bool, int | None]:
    """Vérifie toute la chaîne. Retourne (ok, id de la première entrée invalide)."""
    from .models import GENESIS_HASH

    expected_prev = GENESIS_HASH
    for entry in AuditLog.objects.order_by("id").iterator():
        if entry.prev_hash != expected_prev or entry.compute_hash() != entry.hash:
            return False, entry.pk
        expected_prev = entry.hash
    head = AuditChainHead.objects.filter(pk=1).first()
    if head and head.last_hash != expected_prev:
        return False, None
    return True, None
