"""Première version Android publiée : reprend l'ancien lien APK des paramètres de la plateforme,
ou à défaut la dernière release GitHub (DEFAULT_ANDROID_DOWNLOAD_URL)."""

from django.conf import settings
from django.db import migrations
from django.utils import timezone


def seed(apps, schema_editor):
    AppRelease = apps.get_model("releases", "AppRelease")
    PlatformSettings = apps.get_model("core", "PlatformSettings")
    if AppRelease.objects.exists():
        return
    platform = PlatformSettings.objects.filter(pk=1).first()
    url = (platform.app_apk_url if platform else "") or settings.DEFAULT_ANDROID_DOWNLOAD_URL
    if not url:
        return
    AppRelease.objects.create(
        platform="android",
        version=(platform.app_latest_version if platform else "") or "1.0.0",
        build_number=1,
        external_url=url,
        min_os="Android 7.0",
        is_published=True,
        published_at=timezone.now(),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("releases", "0001_initial"),
        ("core", "0003_platformsettings_deposit_max_and_more"),
    ]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
