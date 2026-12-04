from celery import shared_task

from . import services
from .models import DrawTemplate


@shared_task
def draws_tick():
    return services.tick()


@shared_task
def generate_upcoming_draws():
    created = 0
    for template in DrawTemplate.objects.filter(is_active=True):
        created += len(services.generate_from_template(template))
    return created
