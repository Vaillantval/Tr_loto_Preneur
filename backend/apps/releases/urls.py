"""Liens courts hors préfixe de langue : ils restent identiques partout (QR code, affiches)."""

from django.urls import path

from . import views

app_name = "releases"

urlpatterns = [
    path("app/", views.smart_link, name="smart-link"),
    path("app/masquer/", views.hide_banner, name="hide-banner"),
    path("app/<str:platform>/", views.platform_link, name="platform-link"),
]
