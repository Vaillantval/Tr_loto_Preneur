from django.conf import settings

from apps.releases.services import banner

from .models import MenuLink, PlatformSettings, SiteSettings


def site(request):
    """Identité de l'opérateur, menus et drapeau démo pour tous les gabarits."""
    platform = PlatformSettings.load()
    site_settings = SiteSettings.load()
    links = MenuLink.objects.filter(is_active=True).select_related("page")
    return {
        "site": site_settings,
        "app_banner": banner(request, site_settings),
        "platform": platform,
        "is_demo": settings.IS_DEMO_ENVIRONMENT,
        "header_links": [link for link in links if link.location == MenuLink.Location.HEADER],
        "footer_links": [link for link in links if link.location == MenuLink.Location.FOOTER],
        "site_languages": [
            (code, name) for code, name in settings.LANGUAGES if code in platform.active_languages
        ],
    }
