from django import forms
from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin import AuditedAdminMixin

from . import services
from .models import Sponsor, SponsorContribution


@admin.register(Sponsor)
class SponsorAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "level", "is_public", "total")
    list_filter = ("level", "is_public")
    search_fields = ("name",)
    filter_horizontal = ("users",)

    @admin.display(description=_("total versé (HTG)"))
    def total(self, obj):
        return services.total_contributed(obj)


class ContributionForm(forms.ModelForm):
    class Meta:
        model = SponsorContribution
        fields = [
            "sponsor",
            "amount",
            "department",
            "fund_call",
            "received_at",
            "bank_reference",
            "note",
        ]

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError(_("Montant invalide."))
        return amount


@admin.register(SponsorContribution)
class SponsorContributionAdmin(admin.ModelAdmin):
    """Une contribution enregistrée est une écriture comptable : elle ne se modifie plus."""

    form = ContributionForm
    list_display = ("received_at", "sponsor", "amount", "department", "fund_call", "bank_reference")
    list_filter = ("sponsor", "department")

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields] if obj else []

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if change:  # pragma: no cover - champs en lecture seule
            return
        contribution = services.record_contribution(
            obj.sponsor,
            request.user,
            amount=obj.amount,
            received_at=obj.received_at,
            bank_reference=obj.bank_reference,
            department=obj.department,
            fund_call=obj.fund_call,
            note=obj.note,
        )
        obj.pk = contribution.pk
        obj.entry = contribution.entry
        obj._state.adding = False
