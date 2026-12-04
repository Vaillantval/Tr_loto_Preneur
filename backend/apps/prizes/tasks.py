from celery import shared_task

from .services import expire_unclaimed


@shared_task
def expire_unclaimed_prizes():
    return expire_unclaimed()
