import io

import qrcode
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.phone import normalize_phone
from apps.audit.services import record


class Command(BaseCommand):
    help = (
        "Crée l'appareil TOTP d'un membre du staff et affiche le QR code à scanner "
        "(Google Authenticator, Microsoft Authenticator, Aegis…)."
    )

    def add_arguments(self, parser):
        parser.add_argument("phone_number")
        parser.add_argument(
            "--replace", action="store_true", help="Remplace les appareils existants."
        )

    def handle(self, phone_number, replace=False, **options):
        user = get_user_model().objects.filter(phone_number=normalize_phone(phone_number)).first()
        if user is None or not user.is_staff:
            raise CommandError("Aucun membre du staff avec ce numéro.")
        existing = TOTPDevice.objects.devices_for_user(user)
        if existing.exists() and not replace:
            raise CommandError("Un appareil existe déjà (utilisez --replace).")
        existing.delete()
        device = TOTPDevice.objects.create(user=user, name="Authenticator", confirmed=True)
        record("staff.totp_created", obj=user)
        qr = qrcode.QRCode(border=1)
        qr.add_data(device.config_url)
        buffer = io.StringIO()
        qr.print_ascii(out=buffer)
        self.stdout.write(buffer.getvalue())
        self.stdout.write(f"URL : {device.config_url}")
        self.stdout.write(self.style.SUCCESS("Appareil TOTP créé. Scannez le QR code."))
