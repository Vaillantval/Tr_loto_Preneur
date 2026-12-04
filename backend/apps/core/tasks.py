from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

HEARTBEAT_KEY = "celery:heartbeat"


@shared_task
def heartbeat():
    """Exécutée chaque minute par Celery Beat : prouve que beat et le worker tournent."""
    cache.set(HEARTBEAT_KEY, timezone.now().isoformat(), timeout=None)
