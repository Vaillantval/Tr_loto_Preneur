"""Médias stockés sur le volume (sans R2) : publics en cache, privés sur lien signé."""

import mimetypes

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import storages
from django.http import FileResponse, Http404
from django.views.decorators.http import require_GET
from django.views.static import serve

from .storage import check_signature

# Types affichables dans le navigateur ; tout le reste est proposé en téléchargement.
INLINE_TYPES = {"application/pdf", "image/jpeg", "image/png", "video/mp4", "video/webm"}


@require_GET
def public_media(request, path):
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response["Cache-Control"] = "public, max-age=86400"
    if path.endswith(".apk"):
        response["Content-Type"] = "application/vnd.android.package-archive"
        response["Content-Disposition"] = f'attachment; filename="{path.rsplit("/", 1)[-1]}"'
    return response


@require_GET
def private_media(request, path):
    if not check_signature(path, request.GET.get("t", "")):
        raise Http404
    storage = storages["private"]
    try:
        if not storage.exists(path):
            raise Http404
        handle = storage.open(path, "rb")
    except SuspiciousFileOperation as exc:
        raise Http404 from exc
    content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    response = FileResponse(
        handle,
        content_type=content_type,
        as_attachment=content_type not in INLINE_TYPES,
        filename=path.rsplit("/", 1)[-1],
    )
    response["Cache-Control"] = "private, no-store"
    return response
