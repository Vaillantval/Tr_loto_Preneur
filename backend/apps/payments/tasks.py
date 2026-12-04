from celery import shared_task
from django.conf import settings
from django.core.cache import cache

from . import services
from .models import Withdrawal


@shared_task
def process_webhook_event(event_id):
    services.process_webhook(event_id)


@shared_task
def reconcile_deposits():
    return services.reconcile_deposits()


@shared_task(bind=True)
def withdrawal_queue_tick(self):
    """File des retraits (worker dédié, concurrence 1) : un envoi, puis replanification."""
    if not cache.add(services.QUEUE_LOCK_KEY, "1", timeout=300):
        return "locked"
    try:
        remaining = services._cooldown_remaining()
        if remaining <= 0:
            services.process_next_withdrawal()
            remaining = settings.WITHDRAWAL_COOLDOWN_SECONDS
    finally:
        cache.delete(services.QUEUE_LOCK_KEY)
    eager = getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False)
    if not eager and Withdrawal.objects.filter(status=Withdrawal.Status.QUEUED).exists():
        withdrawal_queue_tick.apply_async(countdown=int(remaining) + 1)
    return "ok"


@shared_task
def verify_sent_withdrawals():
    return services.verify_sent_withdrawals()


@shared_task
def check_merchant_balance():
    balance = services.check_merchant_balance()
    return str(balance) if balance is not None else None
