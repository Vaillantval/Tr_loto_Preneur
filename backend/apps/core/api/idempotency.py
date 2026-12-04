"""En-tête `Idempotency-Key` : rejouer une requête renvoie la même réponse sans refaire l'effet.

Usage sur une vue DRF :

    class DepositCreateView(APIView):
        @idempotent
        def post(self, request): ...
"""

import functools
import hashlib
import json

from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _
from rest_framework.response import Response

from apps.core.exceptions import BusinessError
from apps.core.models import IdempotencyKey

HEADER = "HTTP_IDEMPOTENCY_KEY"


def _request_hash(request) -> str:
    try:
        body = json.dumps(request.data, sort_keys=True, default=str)
    except TypeError:
        body = repr(request.data)
    return hashlib.sha256(f"{request.method}:{request.path}:{body}".encode()).hexdigest()


def idempotent(view_method):
    @functools.wraps(view_method)
    def wrapper(self, request, *args, **kwargs):
        key = (request.META.get(HEADER) or "").strip()
        if not key or len(key) > 100:
            raise BusinessError(
                "idempotency_key_required", _("En-tête Idempotency-Key obligatoire.")
            )
        request_hash = _request_hash(request)
        try:
            with transaction.atomic():
                record = IdempotencyKey.objects.create(
                    user=request.user, key=key, endpoint=request.path, request_hash=request_hash
                )
        except IntegrityError:
            record = IdempotencyKey.objects.get(user=request.user, key=key, endpoint=request.path)
            if record.request_hash != request_hash:
                raise BusinessError(
                    "idempotency_key_reused",
                    _("Cette clé a déjà servi pour une autre requête."),
                    422,
                ) from None
            if record.status_code is None:
                raise BusinessError(
                    "request_in_progress", _("Requête déjà en cours de traitement."), 409
                ) from None
            response = Response(record.response_body, status=record.status_code)
            response["Idempotent-Replay"] = "true"
            return response

        try:
            response = view_method(self, request, *args, **kwargs)
        except Exception:
            record.delete()  # une erreur permet de réessayer avec la même clé
            raise
        if response.status_code >= 500:
            record.delete()
        else:
            record.status_code = response.status_code
            record.response_body = response.data
            record.save(update_fields=["status_code", "response_body"])
        return response

    return wrapper
