"""Routes de l'API mobile v1. Chaque app expose ses routes dans `apps/<app>/api/urls.py`."""

from django.urls import include, path

from apps.impact.api.views import ImpactView, SponsorListView

urlpatterns = [
    path("", include("apps.core.api.urls")),
    path("", include("apps.accounts.api.urls")),
    path("", include("apps.kyc.api.urls")),
    path("", include("apps.wallet.api.urls")),
    path("", include("apps.payments.api.urls")),
    path("", include("apps.draws.api.urls")),
    path("", include("apps.fund.api.urls")),
    path("", include("apps.notifications.api.urls")),
    path("impact/", ImpactView.as_view(), name="api-impact"),
    path("sponsors/", SponsorListView.as_view(), name="api-sponsors"),
]
