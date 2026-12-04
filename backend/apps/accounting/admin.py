from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin import AuditedAdminMixin

from .models import RevenueSplitRule, SaleAllocation


@admin.register(RevenueSplitRule)
class RevenueSplitRuleAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "valid_from",
        "prize_pct",
        "fund_pct",
        "taxes_pct",
        "operations_pct",
        "reserve_pct",
    )

    def get_readonly_fields(self, request, obj=None):
        # Une règle entrée en vigueur ne se modifie plus : on en crée une nouvelle.
        if obj is not None and obj.is_locked:
            return [f.name for f in self.model._meta.fields]
        return ["created_by"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SaleAllocation)
class SaleAllocationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "order", "amount", "rule", "reversed")
    readonly_fields = (
        "order",
        "rule",
        "amount",
        "breakdown",
        "entry",
        "reversal_entry",
        "created_at",
    )

    @admin.display(boolean=True, description=_("annulée"))
    def reversed(self, obj):
        return obj.reversal_entry_id is not None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False
