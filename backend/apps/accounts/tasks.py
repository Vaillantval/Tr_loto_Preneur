from celery import shared_task
from django.utils import timezone

from .models import OTPChallenge


@shared_task
def expire_otp_challenges():
    return OTPChallenge.objects.filter(
        status=OTPChallenge.Status.PENDING, expires_at__lte=timezone.now()
    ).update(status=OTPChallenge.Status.EXPIRED)
