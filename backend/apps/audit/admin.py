from django.contrib import admin, messages
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import BusinessError

from .models import Approval, AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "actor_repr",
        "action",
        "object_type",
        "object_repr",
        "ip_address",
    )
    list_filter = ("action", "object_type")
    search_fields = ("actor_repr", "action", "object_repr", "object_id", "reason")
    date_hierarchy = "created_at"

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Approval)
class ApprovalAdmin(admin.ModelAdmin):
    list_display = ("requested_at", "action", "object_repr", "requested_by", "status", "decided_by")
    list_filter = ("status", "action")
    actions = ["approve_selected", "reject_selected"]

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False

    def _decide(self, request, queryset, decide):
        from . import approvals

        for approval in queryset:
            try:
                decide(approvals, approval)
                self.message_user(request, f"{approval} : OK", messages.SUCCESS)
            except BusinessError as exc:
                self.message_user(request, f"{approval} : {exc.message}", messages.ERROR)

    @admin.action(description=_("Approuver (vous devez être un autre administrateur)"))
    def approve_selected(self, request, queryset):
        self._decide(request, queryset, lambda a, ap: a.approve(ap, request.user))

    @admin.action(description=_("Rejeter"))
    def reject_selected(self, request, queryset):
        self._decide(
            request,
            queryset,
            lambda a, ap: a.reject(ap, request.user, str(_("Rejeté depuis l'admin."))),
        )
