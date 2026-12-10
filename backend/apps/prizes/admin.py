from django import forms
from django.contrib import admin, messages
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import BusinessError

from . import services
from .models import Prize, PrizeCheque


@admin.register(Prize)
class PrizeAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "draw",
        "pool",
        "rank",
        "ticket",
        "user",
        "amount",
        "status",
        "claim_deadline",
    )
    list_filter = ("status",)
    search_fields = ("ticket__code", "user__phone_number", "user__last_name")

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False


class ChequeIssueForm(forms.ModelForm):
    class Meta:
        model = PrizeCheque
        fields = ["prize", "bank", "cheque_number"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prize"].queryset = Prize.objects.filter(
            status=Prize.Status.DECLARED
        ).select_related("ticket", "user")


class ChequeHandOverForm(forms.ModelForm):
    confirm = forms.BooleanField(
        label=_(
            "Je confirme avoir vérifié la pièce d'identité du gagnant et lui avoir remis le chèque."
        ),
        required=False,
    )
    id_number = forms.CharField(label=_("Numéro de la pièce"), max_length=30, required=False)

    class Meta:
        model = PrizeCheque
        fields = ["id_type", "proof"]


@admin.register(PrizeCheque)
class PrizeChequeAdmin(admin.ModelAdmin):
    list_display = (
        "issued_at",
        "prize",
        "bank",
        "cheque_number",
        "amount",
        "status",
        "handed_over_at",
    )
    list_filter = ("status", "bank")
    search_fields = ("cheque_number", "prize__ticket__code", "prize__user__phone_number")

    def get_form(self, request, obj=None, change=False, **kwargs):
        kwargs["form"] = ChequeHandOverForm if obj else ChequeIssueForm
        return super().get_form(request, obj, change, **kwargs)

    def get_fields(self, request, obj=None):
        if obj is None:
            return ["prize", "bank", "cheque_number"]
        if obj.status == PrizeCheque.Status.ISSUED:
            return [
                "prize",
                "bank",
                "cheque_number",
                "amount",
                "issued_at",
                "issued_by",
                "id_type",
                "id_number",
                "proof",
                "confirm",
            ]
        return [
            "prize",
            "bank",
            "cheque_number",
            "amount",
            "status",
            "issued_at",
            "issued_by",
            "handed_over_at",
            "handed_by",
            "id_type",
            "id_number_last4",
        ]

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return []
        fixed = [
            "prize",
            "bank",
            "cheque_number",
            "amount",
            "status",
            "issued_at",
            "issued_by",
            "handed_over_at",
            "handed_by",
            "id_number_last4",
        ]
        if obj.status != PrizeCheque.Status.ISSUED:
            fixed += ["id_type", "proof"]
        return fixed

    def save_model(self, request, obj, form, change):
        try:
            if not change:
                cheque = services.issue_cheque(
                    form.cleaned_data["prize"],
                    request.user,
                    bank=form.cleaned_data["bank"],
                    cheque_number=form.cleaned_data["cheque_number"],
                )
                obj.pk = cheque.pk
            elif form.cleaned_data.get("confirm"):
                services.hand_over_cheque(
                    obj,
                    request.user,
                    id_type=form.cleaned_data.get("id_type") or "",
                    id_number=form.cleaned_data.get("id_number") or "",
                    proof=form.cleaned_data.get("proof"),
                )
        except BusinessError as exc:
            self.message_user(request, exc.message, messages.ERROR)

    def save_related(self, request, form, formsets, change):
        """Rien d'autre à enregistrer : tout passe par les services."""

    def has_delete_permission(self, request, obj=None):
        return False
