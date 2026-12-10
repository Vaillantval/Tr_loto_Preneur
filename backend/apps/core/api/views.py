from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import Department, MenuLink, Page, PlatformSettings, SiteSettings
from apps.releases.services import app_version_payload

from .serializers import (
    DepartmentSerializer,
    MenuLinkSerializer,
    PageDetailSerializer,
    PageListSerializer,
    build_config,
)


class ConfigView(APIView):
    """Identité de l'opérateur et interrupteurs publics, lus par l'app au démarrage."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        data = build_config(request, SiteSettings.load(), PlatformSettings.load())
        links = MenuLink.objects.filter(is_active=True).select_related("page")
        data["menu"] = MenuLinkSerializer(links, many=True).data
        return Response(data)


class AppVersionView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response(app_version_payload(request, PlatformSettings.load()))


class DepartmentListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = DepartmentSerializer
    pagination_class = None
    queryset = Department.objects.filter(is_active=True)


class PageListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PageListSerializer
    pagination_class = None
    queryset = Page.objects.filter(is_published=True)


class PageDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PageDetailSerializer
    lookup_field = "slug"
    queryset = Page.objects.filter(is_published=True)
