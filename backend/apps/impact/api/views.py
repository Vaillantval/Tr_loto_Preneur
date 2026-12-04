from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.impact.models import TransparencyReport
from apps.impact.services import latest_snapshot
from apps.sponsors.models import Sponsor


class ImpactView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        snapshot = latest_snapshot()
        reports = [
            {"month": f"{r.month:%Y-%m}", "pdf": request.build_absolute_uri(r.pdf.url)}
            for r in TransparencyReport.objects.all()[:24]
        ]
        return Response(
            {**snapshot.data, "computed_at": snapshot.computed_at, "transparency_reports": reports}
        )


class SponsorListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        sponsors = sorted(
            Sponsor.objects.filter(is_public=True), key=lambda s: Sponsor.LEVEL_ORDER.index(s.level)
        )
        return Response(
            [
                {
                    "name": s.name,
                    "level": s.level,
                    "level_label": s.get_level_display(),
                    "website": s.website or None,
                    "logo": request.build_absolute_uri(s.logo.url) if s.logo else None,
                }
                for s in sponsors
            ]
        )
