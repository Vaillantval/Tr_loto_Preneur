from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core import media
from apps.core.views import health
from apps.releases.views import download_page

urlpatterns = [
    path("health/", health, name="health"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("api/v1/", include("config.api_urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.releases.urls")),
]

if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    ]

# Pages web : /  (français), /ht/, /en/
urlpatterns += i18n_patterns(
    path("gestion/", admin.site.urls),
    path("", include("apps.draws.urls")),
    path("", include("apps.fund.urls")),
    path("", include("apps.impact.urls")),
    path("", include("apps.sponsors.urls")),
    path("telecharger/", download_page, name="app-download"),
    path("", include("apps.core.urls")),
    prefix_default_language=False,
)

if settings.SERVE_LOCAL_MEDIA:
    # Volume Railway : Django sert les médias (publics en cache, privés sur lien signé).
    urlpatterns = [
        re_path(r"^media/(?P<path>.+)$", media.public_media, name="public-media"),
        re_path(r"^private/(?P<path>.+)$", media.private_media, name="private-media"),
        *urlpatterns,
    ]
