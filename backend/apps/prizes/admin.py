from django.contrib import admin

from .models import Prize


@admin.register(Prize)
class PrizeAdmin(admin.ModelAdmin):
    list_display = ("created_at", "draw", "pool", "rank", "ticket", "user", "amount", "status")
    list_filter = ("status",)
    search_fields = ("ticket__code", "user__phone_number")

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False
