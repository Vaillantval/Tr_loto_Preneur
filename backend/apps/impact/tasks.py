from datetime import date

from celery import shared_task
from django.utils import timezone

from . import services


@shared_task
def compute_snapshot():
    snapshot = services.compute_snapshot()
    today = timezone.localdate()
    if today.day == 1:  # rapport du mois écoulé
        previous = (today.replace(day=1) - timezone.timedelta(days=1)).replace(day=1)
        build_monthly_report.delay(previous.isoformat())
    return snapshot.pk


@shared_task
def build_monthly_report(month):
    """File « files » : le rapport PDF est écrit dans le stockage des fichiers."""
    return services.build_monthly_report(date.fromisoformat(month)).pk
