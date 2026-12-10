from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

HEARTBEAT_KEY = "celery:heartbeat"


@shared_task
def heartbeat():
    """Exécutée chaque minute par Celery Beat : prouve que beat et le worker tournent."""
    cache.set(HEARTBEAT_KEY, timezone.now().isoformat(), timeout=None)


@shared_task
def purge_idempotency_keys():
    from datetime import timedelta

    from .models import IdempotencyKey

    limit = timezone.now() - timedelta(hours=24)
    return IdempotencyKey.objects.filter(created_at__lt=limit).delete()[0]
