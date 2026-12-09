"""Versions de l'application : publication, version courante et lien de téléchargement unique.

Le lien public ne change jamais (`/app/android/`, `/app/ios/`, et `/app/` qui choisit selon
l'appareil) : il redirige vers la version publiée la plus récente, fichier déposé dans le
back-office ou lien externe. Sans version publiée, Android redirige vers
`DEFAULT_ANDROID_DOWNLOAD_URL` (dernière release GitHub).
"""

import hashlib

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.audit.services import record

from .models import AppRelease, version_key

ANDROID = AppRelease.Platform.ANDROID
IOS = AppRelease.Platform.IOS


def current_release(platform):
    """Version publiée la plus récente (numéro de version, puis build)."""
    releases = AppRelease.objects.filter(platform=platform, is_published=True)
    return max(releases, key=lambda r: (version_key(r.version), r.build_number), default=None)


def fallback_url(platform):
    return settings.DEFAULT_ANDROID_DOWNLOAD_URL if platform == ANDROID else ""


def download_url(platform):
    """Adresse vers laquelle redirige le lien unique, ou "" si rien n'est disponible."""
    release = current_release(platform)
    return release.target_url if release else fallback_url(platform)


def is_available(platform):
    return bool(download_url(platform))


def fingerprint(file):
    """Taille et SHA-256 du fichier déposé, affichés pour vérifier l'APK téléchargé."""
    digest = hashlib.sha256()
    file.seek(0)
    for chunk in file.chunks():
        digest.update(chunk)
    file.seek(0)
    return file.size, digest.hexdigest()


@transaction.atomic
def save_release(release, user, *, changed_file=False):
    """Enregistre une version depuis le back-office ; journalise chaque changement."""
    if changed_file and release.file:
        release.file_size, release.sha256 = fingerprint(release.file)
    elif not release.file:
        release.file_size, release.sha256 = None, ""
    created = release.pk is None
    if created:
        release.created_by = user
    if release.is_published and release.published_at is None:
        release.published_at = timezone.now()
    if not release.is_published:
        release.published_at = None
    release.save()
    record(
        "app_release.created" if created else "app_release.updated",
        obj=release,
        actor=user,
        after={
            "platform": release.platform,
            "version": release.version,
            "build_number": release.build_number,
            "is_published": release.is_published,
            "target": release.target_url,
            "sha256": release.sha256,
        },
    )
    return release


def count_download(platform):
    release = current_release(platform)
    if release:
        AppRelease.objects.filter(pk=release.pk).update(download_count=F("download_count") + 1)


def detect_platform(user_agent: str):
    agent = (user_agent or "").lower()
    if "android" in agent:
        return ANDROID
    if any(device in agent for device in ("iphone", "ipad", "ipod")):
        return IOS
    return None


def app_info(request=None):
    """Infos de version pour l'API de configuration et la page de téléchargement."""
    data = {}
    for platform in (ANDROID, IOS):
        release = current_release(platform)
        url = f"/app/{platform}/"
        if request is not None:
            url = request.build_absolute_uri(url)
        data[platform] = {
            "available": bool(release) or bool(fallback_url(platform)),
            "version": release.version if release else None,
            "build_number": release.build_number if release else None,
            "min_os": release.min_os if release else "",
            "notes": release.notes if release else "",
            "size": release.file_size if release else None,
            "sha256": release.sha256 if release else "",
            "published_at": release.published_at if release else None,
            "download_url": url,
        }
    return data


# Pages où la bannière n'a pas sa place : back-office, paiement (ouvert dans la WebView de
# l'app), liens de téléchargement eux-mêmes.
BANNER_EXCLUDED_PREFIXES = ("/paiement/", "/gestion/", "/app/", "/telecharger/")


def banner(request, site):
    """Bannière d'invitation à installer l'app, ou None.

    Android : bouton vers l'APK ; iPhone : seulement si une version iOS est publiée ;
    ordinateur : vers la page de téléchargement (QR code et instructions).
    """
    if not site.app_banner_enabled or request.COOKIES.get("app_banner") == "hidden":
        return None
    path = request.path
    for code in ("ht", "en"):
        if path.startswith(f"/{code}/"):
            path = path[len(code) + 1 :]
    if path.startswith(BANNER_EXCLUDED_PREFIXES):
        return None
    agent = request.headers.get("User-Agent", "")
    if "; wv)" in agent:  # WebView Android (l'app elle-même)
        return None
    platform = detect_platform(agent)
    if platform is None:
        if not is_available(ANDROID) and not is_available(IOS):
            return None
        return {"platform": None, "href": "/telecharger/"}
    if not is_available(platform):
        return None
    release = current_release(platform)
    return {
        "platform": platform,
        "href": f"/app/{platform}/",
        "version": release.version if release else None,
    }


def app_version_payload(request, platform_settings):
    """Bloc « app » de l'API : version minimale imposée, dernière version, lien unique."""
    info = app_info(request)
    android = info[ANDROID]
    return {
        "min_version": platform_settings.app_min_version,
        "latest_version": android["version"] or platform_settings.app_min_version,
        "apk_url": android["download_url"] if android["available"] else None,
        "download_page_url": request.build_absolute_uri("/telecharger/"),
        "android": android,
        "ios": info[IOS],
    }
