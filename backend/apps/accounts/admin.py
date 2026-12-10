from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from apps.audit.services import record
from apps.core.admin import AuditedAdminMixin

from .forms import StaffUserChangeForm, StaffUserCreationForm
from .models import Device, OTPChallenge, TermsAcceptance, User


class DeviceInline(admin.TabularInline):
    model = Device
    fields = ("device_id", "platform", "app_version", "last_ip", "first_seen_at", "last_seen_at")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(User)
class UserAdmin(AuditedAdminMixin, BaseUserAdmin):
    form = StaffUserChangeForm
    add_form = StaffUserCreationForm
    ordering = ("-date_joined",)
    list_display = (
        "phone_number",
        "first_name",
        "last_name",
        "department",
        "is_active",
        "is_staff",
        "date_joined",
    )
    list_filter = ("is_active", "is_staff", "groups", "department")
    search_fields = ("phone_number", "first_name", "last_name", "email")
    readonly_fields = ("public_id", "date_joined", "last_login", "failed_login_attempts")
    inlines = [DeviceInline]
    actions = ["unlock_accounts"]
    fieldsets = (
        (None, {"fields": ("public_id", "phone_number", "password")}),
        (
            _("Identité"),
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "date_of_birth",
                    "department",
                    "preferred_language",
                    "phone_verified_at",
                )
            },
        ),
        (
            _("Accès et rôles"),
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        (
            _("Sécurité et jeu responsable"),
            {"fields": ("failed_login_attempts", "locked_until", "self_excluded_until")},
        ),
        (_("Dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_number", "usable_password", "password1", "password2"),
            },
        ),
    )

    @admin.action(description=_("Déverrouiller les comptes sélectionnés"))
    def unlock_accounts(self, request, queryset):
        for user in queryset.filter(locked_until__isnull=False):
            user.locked_until = None
            user.failed_login_attempts = 0
            user.save(update_fields=["locked_until", "failed_login_attempts"])
            record("account.unlocked", obj=user, request=request)
        self.message_user(request, _("Comptes déverrouillés."), messages.SUCCESS)


class ReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OTPChallenge)
class OTPChallengeAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "phone_number", "purpose", "status", "attempts", "provider")
    list_filter = ("purpose", "status", "provider")
    search_fields = ("phone_number",)


@admin.register(TermsAcceptance)
class TermsAcceptanceAdmin(ReadOnlyAdmin):
    list_display = ("accepted_at", "user", "page_version", "ip_address")
    search_fields = ("user__phone_number",)
