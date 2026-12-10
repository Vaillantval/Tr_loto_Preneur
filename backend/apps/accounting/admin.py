from django import forms
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.core.admin import AuditedAdminMixin
from apps.core.exceptions import BusinessError
from apps.sponsors.models import Sponsor

from . import services
from .models import FundTopUp, RevenueSplitRule, SaleAllocation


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


class TopUpRequestForm(forms.Form):
    source = forms.ChoiceField(label=_("Source"), choices=FundTopUp.Source.choices)
    sponsor = forms.ModelChoiceField(
        label=_("Sponsor"), required=False, queryset=Sponsor.objects.all()
    )
    reason = forms.CharField(
        label=_("Motif"), required=False, widget=forms.Textarea(attrs={"rows": 2})
    )


@admin.register(FundTopUp)
class FundTopUpAdmin(admin.ModelAdmin):
    list_display = (
        "month",
        "department",
        "minimum",
        "received",
        "amount",
        "status",
        "source",
        "action",
    )
    list_filter = ("status", "month", "department")

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="")
    def action(self, obj):
        if obj.status != FundTopUp.Status.PROPOSED:
            return "—"
        return format_html(
            '<a class="button" href="{}">{}</a>',
            reverse("admin:accounting_fundtopup_decide", args=[obj.pk]),
            _("Décider"),
        )

    def get_urls(self):
        return [
            path(
                "<int:pk>/decide/",
                self.admin_site.admin_view(self.decide_view),
                name="accounting_fundtopup_decide",
            ),
            *super().get_urls(),
        ]

    def decide_view(self, request, pk):
        topup = get_object_or_404(FundTopUp, pk=pk)
        form = TopUpRequestForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            data = form.cleaned_data
            try:
                if "waive" in request.POST:
                    services.waive_topup(topup, request.user, data["reason"])
                    self.message_user(request, _("Abondement écarté."), messages.SUCCESS)
                else:
                    services.request_topup(
                        topup,
                        request.user,
                        source=data["source"],
                        sponsor=data["sponsor"],
                        reason=data["reason"],
                    )
                    self.message_user(
                        request,
                        _("Abondement demandé : un second administrateur doit le valider."),
                        messages.SUCCESS,
                    )
                return redirect("admin:accounting_fundtopup_changelist")
            except BusinessError as exc:
                form.add_error(None, exc.message)
        return render(
            request,
            "admin/accounting/topup_decide.html",
            {
                **self.admin_site.each_context(request),
                "form": form,
                "topup": topup,
                "opts": self.model._meta,
                "title": _("Abondement du Fonds"),
            },
        )
