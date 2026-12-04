from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import LedgerAccount, LedgerEntry, LedgerLine, Wallet


class ReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LedgerAccount)
class LedgerAccountAdmin(ReadOnlyAdmin):
    list_display = ("code", "name", "kind", "owner", "current_balance")
    list_filter = ("kind",)
    search_fields = ("code", "name", "owner__phone_number")

    @admin.display(description=_("solde (HTG)"))
    def current_balance(self, obj):
        return obj.balance()


class LedgerLineInline(admin.TabularInline):
    model = LedgerLine
    fields = ("account", "debit", "credit")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(LedgerEntry)
class LedgerEntryAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "reference", "kind", "description")
    list_filter = ("kind",)
    search_fields = ("reference", "description")
    date_hierarchy = "created_at"
    inlines = [LedgerLineInline]


@admin.register(Wallet)
class WalletAdmin(ReadOnlyAdmin):
    list_display = ("user", "available_balance", "winnings_balance", "locked_balance")
    search_fields = ("user__phone_number", "user__last_name")

    @admin.display(description=_("dépôts"))
    def available_balance(self, obj):
        return obj.available.balance()

    @admin.display(description=_("gains"))
    def winnings_balance(self, obj):
        return obj.winnings.balance()

    @admin.display(description=_("bloqué"))
    def locked_balance(self, obj):
        return obj.locked.balance()
