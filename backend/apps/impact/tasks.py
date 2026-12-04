from celery import shared_task
from django.utils import timezone

from . import services


@shared_task
def compute_snapshot():
    snapshot = services.compute_snapshot()
    today = timezone.localdate()
    if today.day == 1:  # rapport du mois écoulé
        previous = (today.replace(day=1) - timezone.timedelta(days=1)).replace(day=1)
        services.build_monthly_report(previous)
    return snapshot.pk
