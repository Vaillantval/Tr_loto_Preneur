from celery import shared_task
from django.utils import timezone

from .services import propose_topups


@shared_task
def propose_monthly_topups():
    """Le 1er du mois : propositions d'abondement pour le mois écoulé."""
    today = timezone.localdate()
    if today.day != 1:
        return 0
    previous = (today.replace(day=1) - timezone.timedelta(days=1)).replace(day=1)
    return len(propose_topups(previous))
