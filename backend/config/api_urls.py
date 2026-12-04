"""Routes de l'API mobile v1. Chaque app expose ses routes dans `apps/<app>/api/urls.py`."""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.api.urls")),
]
