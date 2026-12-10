from modeltranslation.translator import TranslationOptions, register

from .models import MenuLink, Page, SiteSettings


@register(SiteSettings)
class SiteSettingsTranslation(TranslationOptions):
    fields = ("tagline", "header_text", "footer_text", "address", "app_banner_text")


@register(Page)
class PageTranslation(TranslationOptions):
    fields = ("title", "body")


@register(MenuLink)
class MenuLinkTranslation(TranslationOptions):
    fields = ("label",)
