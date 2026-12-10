from django.shortcuts import render

from apps.sponsors.models import Sponsor

from .models import TransparencyReport
from .services import latest_snapshot


def impact(request):
    return render(
        request,
        "impact/impact.html",
        {"snapshot": latest_snapshot(), "reports": TransparencyReport.objects.all()[:24]},
    )


def partners(request):
    sponsors = sorted(
        Sponsor.objects.filter(is_public=True), key=lambda s: Sponsor.LEVEL_ORDER.index(s.level)
    )
    return render(request, "sponsors/partners.html", {"sponsors": sponsors})
