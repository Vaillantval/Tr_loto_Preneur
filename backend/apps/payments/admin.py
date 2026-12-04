from django.contrib import admin, messages
from django.utils.translation import gettext_lazy as _

from apps.core.admin import AuditedAdminMixin
from apps.core.exceptions import BusinessError

from . import services
from .models import Deposit, PaymentWebhookEvent, Withdrawal, WithdrawalAttempt, WithdrawalFeeRule


class ReadOnlyMixin:
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Deposit)
class DepositAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("created_at", "reference", "user", "amount", "method", "status")
    list_filter = ("status", "method", "gateway")
    search_fields = ("reference", "transaction_id", "provider_reference", "user__phone_number")
    date_hierarchy = "created_at"
    actions = ["verify_now"]

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    @admin.action(description=_("Vérifier maintenant auprès de PlopPlop"))
    def verify_now(self, request, queryset):
        confirmed = 0
        for deposit in queryset.exclude(status__in=["confirmed", "failed", "anomaly"]):
            if services.confirm_deposit(deposit).status == Deposit.Status.CONFIRMED:
                confirmed += 1
        self.message_user(
            request, _("%(n)s dépôt(s) confirmé(s).") % {"n": confirmed}, messages.SUCCESS
        )


class WithdrawalAttemptInline(admin.TabularInline):
    model = WithdrawalAttempt
    fields = ("created_at", "outcome", "error_code", "message")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Withdrawal)
class WithdrawalAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = (
        "created_at",
        "reference",
        "user",
        "amount",
        "estimated_fee",
        "actual_fee",
        "method",
        "status",
        "attempts",
    )
    list_filter = ("status", "method", "purpose")
    search_fields = ("reference", "transaction_id", "recipient", "user__phone_number")
    date_hierarchy = "created_at"
    inlines = [WithdrawalAttemptInline]
    actions = ["verify_now", "cancel_queued", "mark_failed"]

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    @admin.action(description=_("Vérifier l'issue auprès de PlopPlop"))
    def verify_now(self, request, queryset):
        for withdrawal in queryset.filter(status__in=["sent", "sending"]):
            services.verify_withdrawal(withdrawal)
        self.message_user(request, _("Vérification effectuée."), messages.SUCCESS)

    @admin.action(description=_("Annuler (retraits en file uniquement, fonds débloqués)"))
    def cancel_queued(self, request, queryset):
        for withdrawal in queryset:
            try:
                services.cancel_withdrawal(
                    withdrawal, request.user, str(_("Annulé par l'administration."))
                )
            except BusinessError as exc:
                self.message_user(
                    request, f"{withdrawal.reference} : {exc.message}", messages.WARNING
                )

    @admin.action(
        description=_("Marquer échoué après vérification chez PlopPlop (fonds débloqués)")
    )
    def mark_failed(self, request, queryset):
        for withdrawal in queryset.filter(status__in=["sent", "sending"]):
            services._complete_failure(
                withdrawal, str(_("Échec confirmé par l'administration.")), actor=request.user
            )
        self.message_user(request, _("Retraits marqués échoués."), messages.SUCCESS)


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(ReadOnlyMixin, admin.ModelAdmin):
    list_display = ("received_at", "event", "reference", "signature_valid", "status")
    list_filter = ("status", "event", "signature_valid")
    search_fields = ("reference",)

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"


@admin.register(WithdrawalFeeRule)
class WithdrawalFeeRuleAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = ("method", "rate_percent", "fixed_fee", "min_fee", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False
