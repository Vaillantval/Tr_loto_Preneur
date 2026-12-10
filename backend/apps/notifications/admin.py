from django.contrib import admin
from modeltranslation.admin import TabbedTranslationAdmin

from apps.core.admin import AuditedAdminMixin

from .models import Notification, NotificationTemplate, PushToken


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(AuditedAdminMixin, TabbedTranslationAdmin):
    list_display = ("event", "channel", "subject", "is_active")
    list_filter = ("channel", "is_active", "event")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "event", "channel", "status", "attempts", "read_at")
    list_filter = ("channel", "status", "event")
    search_fields = ("user__phone_number",)

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(PushToken)
class PushTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "created_at", "last_seen_at")
    search_fields = ("user__phone_number",)
    readonly_fields = ("user", "token", "platform", "created_at", "last_seen_at")

    def has_add_permission(self, request):
        return False
