"""Routes de l'API mobile v1. Chaque app expose ses routes dans `apps/<app>/api/urls.py`."""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.api.urls")),
    path("", include("apps.accounts.api.urls")),
    path("", include("apps.kyc.api.urls")),
    path("", include("apps.wallet.api.urls")),
    path("", include("apps.payments.api.urls")),
    path("", include("apps.draws.api.urls")),
]
