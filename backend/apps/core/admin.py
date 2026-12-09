from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin

from apps.audit.services import diff, record, snapshot

from .models import Department, MenuLink, Page, PageVersion, PlatformSettings, SiteSettings

admin.site.site_header = _("LotoPreneur — Gestion")
admin.site.site_title = _("LotoPreneur")


class AuditedAdminMixin:
    """Journalise chaque modification faite depuis le back-office (valeurs avant / après)."""

    audit_exclude = ("password",)  # jamais de secret dans le journal

    def save_model(self, request, obj, form, change):
        exclude = list(self.audit_exclude)
        before = (
            snapshot(type(obj).objects.get(pk=obj.pk), exclude=exclude) if change and obj.pk else {}
        )
        super().save_model(request, obj, form, change)
        after = snapshot(obj, exclude=exclude)
        b, a = diff(before, after)
        if b or a:
            action = f"{obj._meta.model_name}.{'updated' if change else 'created'}"
            record(action, obj=obj, before=b, after=a, request=request)

    def save_related(self, request, form, formsets, change):
        """Trace aussi les changements de rôles (groupes) et permissions."""
        obj = form.instance
        tracked = [f.name for f in obj._meta.many_to_many if f.name in form.cleaned_data]
        before = (
            {name: sorted(getattr(obj, name).values_list("pk", flat=True)) for name in tracked}
            if change
            else {}
        )
        super().save_related(request, form, formsets, change)
        after = {name: sorted(getattr(obj, name).values_list("pk", flat=True)) for name in tracked}
        b, a = diff(before, after) if change else ({}, {})
        if b or a:
            record(
                f"{obj._meta.model_name}.relations_updated",
                obj=obj,
                before=b,
                after=a,
                request=request,
            )


class SingletonAdmin(AuditedAdminMixin, admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = self.model.load()
        meta = self.model._meta
        return redirect(reverse(f"admin:{meta.app_label}_{meta.model_name}_change", args=[obj.pk]))


@admin.register(SiteSettings)
class SiteSettingsAdmin(SingletonAdmin, TabbedTranslationAdmin):
    fieldsets = (
        (
            _("Identité"),
            {
                "fields": (
                    "name",
                    "tagline",
                    "logo",
                    "logo_dark",
                    "favicon",
                    "app_icon",
                    "primary_color",
                    "secondary_color",
                )
            },
        ),
        (_("Header et footer"), {"fields": ("header_text", "footer_text")}),
        (_("Contact"), {"fields": ("address", "phone", "whatsapp", "email")}),
        (
            _("Réseaux sociaux"),
            {"fields": ("facebook_url", "instagram_url", "youtube_url", "tiktok_url", "x_url")},
        ),
        (_("Mentions légales"), {"fields": ("legal_entity", "license_number")}),
        (_("Application mobile"), {"fields": ("app_banner_enabled", "app_banner_text")}),
    )


@admin.register(PlatformSettings)
class PlatformSettingsAdmin(SingletonAdmin):
    """Réservé au superadmin : interrupteurs globaux."""

    fieldsets = (
        (
            _("Inscription et KYC"),
            {"fields": ("otp_required", "kyc_level_required_for_withdrawal")},
        ),
        (
            _("Dépôts et retraits"),
            {
                "fields": (
                    "deposit_min",
                    "deposit_max",
                    "deposit_withdrawable",
                    "withdrawal_min",
                    "withdrawal_max",
                    "withdrawal_daily_max",
                )
            },
        ),
        (_("Gains et Fonds"), {"fields": ("prize_claim_days", "fund_monthly_minimum")}),
        (_("Langues et paiements"), {"fields": ("enabled_languages", "enabled_payment_methods")}),
        (
            _("Application mobile"),
            {
                "fields": ("app_min_version",),
                "description": _(
                    "Version en dessous de laquelle l'app impose la mise à jour. Les versions "
                    "proposées au téléchargement se gèrent dans « Versions de l'application »."
                ),
            },
        ),
    )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Department)
class DepartmentAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "code", "order", "is_active")
    list_editable = ("order", "is_active")

    def has_delete_permission(self, request, obj=None):
        return False


class PageVersionInline(admin.TabularInline):
    model = PageVersion
    extra = 0
    fields = ("number", "published_at", "published_by")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Page)
class PageAdmin(AuditedAdminMixin, TabbedTranslationAdmin):
    list_display = (
        "title",
        "kind",
        "slug",
        "is_published",
        "current_version",
        "show_in_footer",
        "order",
    )
    list_filter = ("kind", "is_published")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [PageVersionInline]
    actions = ["publish_new_version"]

    @admin.action(description=_("Publier une nouvelle version (CGU, Règlement, Confidentialité)"))
    def publish_new_version(self, request, queryset):
        for page in queryset:
            version = page.publish_new_version(user=request.user)
            record(
                "page.version_published",
                obj=page,
                after={"version": version.number},
                request=request,
            )
        self.message_user(request, _("Nouvelle version publiée."), messages.SUCCESS)


@admin.register(MenuLink)
class MenuLinkAdmin(AuditedAdminMixin, TabbedTranslationAdmin):
    list_display = ("label", "location", "page", "url", "order", "is_active")
    list_filter = ("location", "is_active")
    list_editable = ("order", "is_active")
