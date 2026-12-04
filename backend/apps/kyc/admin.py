from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import BusinessError

from . import services
from .models import KYCDocument, KYCProfile, KYCReview


class KYCDocumentInline(admin.TabularInline):
    model = KYCDocument
    fields = ("kind", "uploaded_at", "view_link")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description=_("fichier"))
    def view_link(self, obj):
        # URL signée de courte durée sur le stockage privé
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">{}</a>', obj.file.url, _("Ouvrir")
        )


class KYCReviewInline(admin.TabularInline):
    model = KYCReview
    fields = ("created_at", "reviewer", "level", "decision", "reason")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(KYCProfile)
class KYCProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "level", "requested_level", "status", "submitted_at")
    list_filter = ("status", "level")
    search_fields = ("user__phone_number", "user__last_name")
    readonly_fields = (
        "user",
        "level",
        "requested_level",
        "status",
        "id_type",
        "id_number_last4",
        "submitted_at",
        "updated_at",
    )
    inlines = [KYCDocumentInline, KYCReviewInline]
    actions = ["approve", "reject"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def _review(self, request, queryset, decision, reason=""):
        done = 0
        for profile in queryset:
            try:
                services.review(profile, request.user, decision, reason)
                done += 1
            except BusinessError as exc:
                self.message_user(request, f"{profile.user} : {exc.message}", messages.WARNING)
        if done:
            self.message_user(
                request, _("%(n)s demande(s) traitée(s).") % {"n": done}, messages.SUCCESS
            )

    @admin.action(description=_("Valider les demandes sélectionnées"))
    def approve(self, request, queryset):
        self._review(request, queryset, KYCReview.Decision.APPROVED)

    @admin.action(description=_("Refuser (pièces illisibles ou non conformes)"))
    def reject(self, request, queryset):
        self._review(
            request,
            queryset,
            KYCReview.Decision.REJECTED,
            reason=str(_("Pièces illisibles ou non conformes.")),
        )
