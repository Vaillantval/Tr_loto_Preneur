import base64

import qrcode
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET
from qrcode.image.svg import SvgPathImage

from . import services
from .models import AppRelease

BANNER_COOKIE = "app_banner"
BANNER_HIDE_DAYS = 30


@require_GET
def smart_link(request):
    """Lien unique à partager (réseaux sociaux, QR code) : choisit selon l'appareil."""
    platform = services.detect_platform(request.headers.get("User-Agent", ""))
    if platform and services.is_available(platform):
        return platform_link(request, platform)
    return redirect("app-download")


@require_GET
def platform_link(request, platform):
    if platform not in AppRelease.Platform.values:
        raise Http404
    url = services.download_url(platform)
    if not url:
        return redirect("app-download")
    services.count_download(platform)
    return redirect(url)


def qr_code_data_uri(url):
    """QR code SVG du lien unique (affiches, flyers), sans fichier ni service externe."""
    image = qrcode.make(url, image_factory=SvgPathImage, box_size=10, border=2)
    svg = image.to_string(encoding="unicode")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


@require_GET
def download_page(request):
    info = services.app_info(request)
    share_url = request.build_absolute_uri(reverse("releases:smart-link"))
    return render(
        request,
        "releases/download.html",
        {
            "android": info["android"],
            "ios": info["ios"],
            "share_url": share_url,
            "qr_code": qr_code_data_uri(share_url),
        },
    )


@require_GET
def hide_banner(request):
    target = request.GET.get("next", "/")
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = "/"
    response = redirect(target)
    response.set_cookie(
        BANNER_COOKIE,
        "hidden",
        max_age=BANNER_HIDE_DAYS * 86400,
        secure=request.is_secure(),
        httponly=True,
        samesite="Lax",
    )
    return response
