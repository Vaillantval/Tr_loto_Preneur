from celery import shared_task

from . import services
from .models import DrawSnapshot, DrawTemplate


@shared_task
def draws_tick():
    return services.tick()


@shared_task
def generate_upcoming_draws():
    created = 0
    for template in DrawTemplate.objects.filter(is_active=True):
        created += len(services.generate_from_template(template))
    return created


@shared_task
def render_snapshot_pdf(snapshot_id):
    """File « files » : écrit dans le stockage des fichiers."""
    snapshot = DrawSnapshot.objects.filter(pk=snapshot_id).select_related("pool__draw").first()
    if snapshot is None:  # liste refaite entre-temps (décision de seuil)
        return None
    return services.render_snapshot_pdf(snapshot).pdf.name
