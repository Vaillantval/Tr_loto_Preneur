from django.conf import settings

from .models import MenuLink, PlatformSettings, SiteSettings


def site(request):
    """Identité de l'opérateur, menus et drapeau démo pour tous les gabarits."""
    platform = PlatformSettings.load()
    links = MenuLink.objects.filter(is_active=True).select_related("page")
    return {
        "site": SiteSettings.load(),
        "platform": platform,
        "is_demo": settings.IS_DEMO_ENVIRONMENT,
        "header_links": [link for link in links if link.location == MenuLink.Location.HEADER],
        "footer_links": [link for link in links if link.location == MenuLink.Location.FOOTER],
        "site_languages": [
            (code, name) for code, name in settings.LANGUAGES if code in platform.active_languages
        ],
    }
