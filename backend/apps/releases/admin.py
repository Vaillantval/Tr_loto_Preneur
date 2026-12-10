from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin

from apps.audit.services import record

from . import services
from .models import AppRelease


@admin.register(AppRelease)
class AppReleaseAdmin(TabbedTranslationAdmin):
    list_display = (
        "__str__",
        "is_published",
        "is_current",
        "published_at",
        "download_count",
        "source",
    )
    list_filter = ("platform", "is_published")
    readonly_fields = (
        "public_link",
        "file_size",
        "sha256",
        "published_at",
        "download_count",
        "created_by",
    )
    fieldsets = (
        (None, {"fields": ("platform", "version", "build_number", "is_published")}),
        (
            _("Fichier ou lien"),
            {
                "fields": ("file", "external_url"),
                "description": _(
                    "Android : déposer l'APK signé ou indiquer le lien de la release GitHub. "
                    "iOS : lien App Store ou TestFlight."
                ),
            },
        ),
        (_("Informations affichées"), {"fields": ("min_os", "notes")}),
        (
            _("Suivi"),
            {
                "fields": (
                    "public_link",
                    "file_size",
                    "sha256",
                    "published_at",
                    "download_count",
                    "created_by",
                )
            },
        ),
    )

    @admin.display(boolean=True, description=_("version courante"))
    def is_current(self, obj):
        current = services.current_release(obj.platform)
        return current is not None and current.pk == obj.pk

    @admin.display(description=_("source"))
    def source(self, obj):
        return _("fichier déposé") if obj.file else obj.external_url

    @admin.display(description=_("lien public unique"))
    def public_link(self, obj):
        path = f"/app/{obj.platform}/" if obj.platform else "/app/"
        return format_html('<a href="{0}" target="_blank" rel="noopener">{0}</a>', path)

    def save_model(self, request, obj, form, change):
        services.save_release(obj, request.user, changed_file="file" in form.changed_data)

    def delete_model(self, request, obj):
        record(
            "app_release.deleted",
            obj=obj,
            before={"platform": obj.platform, "version": obj.version},
            request=request,
        )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            self.delete_model(request, obj)
