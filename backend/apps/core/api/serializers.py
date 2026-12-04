from django.conf import settings
from rest_framework import serializers

from apps.core.markdown import render_markdown
from apps.core.models import Department, MenuLink, Page


def _abs(request, field):
    if not field:
        return None
    url = field.url
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["code", "name"]


class MenuLinkSerializer(serializers.ModelSerializer):
    href = serializers.CharField(read_only=True)

    class Meta:
        model = MenuLink
        fields = ["location", "label", "href"]


class PageListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = ["slug", "kind", "title", "current_version", "updated_at"]


class PageDetailSerializer(PageListSerializer):
    body_html = serializers.SerializerMethodField()

    class Meta(PageListSerializer.Meta):
        fields = [*PageListSerializer.Meta.fields, "body", "body_html"]

    def get_body_html(self, obj) -> str:
        return render_markdown(obj.body)


def build_config(request, site, platform) -> dict:
    """Configuration publique lue par l'app au démarrage (identité, langues, interrupteurs)."""
    return {
        "site": {
            "name": site.name,
            "tagline": site.tagline,
            "logo": _abs(request, site.logo),
            "logo_dark": _abs(request, site.logo_dark),
            "favicon": _abs(request, site.favicon),
            "app_icon": _abs(request, site.app_icon),
            "primary_color": site.primary_color,
            "secondary_color": site.secondary_color,
            "header_text": site.header_text,
            "footer_text": site.footer_text,
            "contact": {
                "address": site.address,
                "phone": site.phone,
                "whatsapp": site.whatsapp,
                "email": site.email,
            },
            "social": {
                "facebook": site.facebook_url,
                "instagram": site.instagram_url,
                "youtube": site.youtube_url,
                "tiktok": site.tiktok_url,
                "x": site.x_url,
            },
            "legal": {"entity": site.legal_entity, "license_number": site.license_number},
        },
        "languages": [
            {"code": code, "name": name}
            for code, name in settings.LANGUAGES
            if code in platform.active_languages
        ],
        "default_language": settings.LANGUAGE_CODE,
        "demo_mode": platform.demo_mode,
        "otp_required": platform.otp_required,
        "payment_methods": platform.active_payment_methods,
        "withdrawal": {
            "min": str(platform.withdrawal_min),
            "max": str(platform.withdrawal_max),
            "deposit_withdrawable": platform.deposit_withdrawable,
        },
        "app": {
            "min_version": platform.app_min_version,
            "latest_version": platform.app_latest_version,
            "apk_url": platform.app_apk_url or None,
        },
    }
