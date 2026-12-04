from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .models import Page
from .tasks import HEARTBEAT_KEY

HEARTBEAT_MAX_AGE_SECONDS = 180


@never_cache
def health(request):
    """Sonde de santé Railway : base obligatoire ; cache et Celery informatifs."""
    checks = {"environment": settings.APP_ENVIRONMENT}
    status = 200
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001
        checks["database"] = "error"
        status = 503
    try:
        cache.set("health:ping", "1", 10)
        checks["cache"] = "ok" if cache.get("health:ping") == "1" else "error"
    except Exception:  # noqa: BLE001
        checks["cache"] = "error"
    beat = cache.get(HEARTBEAT_KEY) if checks.get("cache") == "ok" else None
    if beat:
        age = (timezone.now() - datetime.fromisoformat(beat)).total_seconds()
        checks["celery"] = "ok" if age <= HEARTBEAT_MAX_AGE_SECONDS else "stale"
    else:
        checks["celery"] = "unknown"
    checks["status"] = "ok" if status == 200 else "error"
    return JsonResponse(checks, status=status)


def home(request):
    from apps.draws.models import Draw

    upcoming = Draw.objects.filter(status__in=[Draw.Status.SCHEDULED, Draw.Status.OPEN]).order_by(
        "draw_at"
    )[:5]
    return render(request, "core/home.html", {"upcoming": upcoming})


def page_detail(request, slug):
    page = get_object_or_404(Page, slug=slug, is_published=True)
    return render(request, "core/page_detail.html", {"page": page})
