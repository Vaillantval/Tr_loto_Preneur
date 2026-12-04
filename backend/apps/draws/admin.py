from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.audit.models import Approval
from apps.core.admin import AuditedAdminMixin
from apps.core.exceptions import BusinessError

from . import physical, services
from .models import (
    Draw,
    DrawCancellation,
    DrawMode,
    DrawPool,
    DrawTemplate,
    Order,
    PhysicalDrawRecord,
    ThresholdAction,
    Ticket,
)

CONFIG_FIELDSETS = (
    (_("Mode"), {"fields": ("geo_mode", "draw_mode", "department_choice")}),
    (
        _("Billets et gains"),
        {
            "fields": (
                "ticket_price",
                "prize_type",
                "prize_amount",
                "prize_percent",
                "winners_count",
                "one_prize_per_player",
                "max_tickets_per_player",
            )
        },
    ),
    (_("Seuil minimum"), {"fields": ("min_tickets", "below_threshold_action")}),
    (
        _("Tirage physique"),
        {
            "classes": ("collapse",),
            "fields": ("location", "broadcast_url", "witnesses", "physical_method"),
        },
    ),
)


@admin.register(DrawTemplate)
class DrawTemplateAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "weekday",
        "draw_time",
        "geo_mode",
        "draw_mode",
        "ticket_price",
        "is_active",
    )
    list_filter = ("is_active", "geo_mode", "draw_mode")
    fieldsets = (
        (None, {"fields": ("name", "is_active")}),
        (
            _("Calendrier (heure de Port-au-Prince)"),
            {"fields": ("weekday", "draw_time", "close_minutes_before", "open_days_before")},
        ),
        *CONFIG_FIELDSETS,
    )


class DrawPoolInline(admin.TabularInline):
    model = DrawPool
    fields = (
        "key",
        "department",
        "status",
        "decision",
        "ticket_count",
        "sales_total",
        "winners_count",
        "prize_amount",
        "prize_total",
    )
    extra = 0
    can_delete = False

    def get_readonly_fields(self, request, obj=None):
        fields = [f for f in self.fields if f != "decision"]
        if obj is None or obj.status != Draw.Status.DECISION_REQUIRED:
            fields.append("decision")
        return fields

    def has_add_permission(self, request, obj=None):
        return False


class DrawActionForm(ActionForm):
    reason = forms.CharField(
        label=_("Motif"), required=False, widget=forms.TextInput(attrs={"size": 40})
    )
    mode = forms.ChoiceField(
        label=_("Billets"), required=False, choices=DrawCancellation.Mode.choices
    )


@admin.register(Draw)
class DrawAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "status",
        "geo_mode",
        "draw_mode",
        "ticket_price",
        "sales_close_at",
        "draw_at",
    )
    list_filter = ("status", "geo_mode", "draw_mode")
    search_fields = ("name",)
    date_hierarchy = "draw_at"
    inlines = [DrawPoolInline]
    action_form = DrawActionForm
    actions = [
        "schedule_draws",
        "open_sales_now",
        "apply_threshold_decisions",
        "request_cancellation",
    ]
    fieldsets = (
        (None, {"fields": ("name", "status", "template")}),
        (_("Calendrier"), {"fields": ("sales_open_at", "sales_close_at", "draw_at")}),
        *CONFIG_FIELDSETS,
        (
            _("Transparence"),
            {
                "fields": (
                    "config_hash",
                    "seed_commitment",
                    "drand_round",
                    "pool_order",
                    "published_at",
                    "physical_results_link",
                )
            },
        ),
    )

    def get_urls(self):
        return [
            path(
                "<int:pk>/physical-results/",
                self.admin_site.admin_view(self.physical_results_view),
                name="draws_draw_physical_results",
            ),
            *super().get_urls(),
        ]

    @admin.display(description=_("Résultats du tirage physique"))
    def physical_results_link(self, obj):
        if (
            obj is None
            or obj.draw_mode != DrawMode.PHYSICAL
            or obj.status not in {Draw.Status.CLOSED, Draw.Status.PENDING_VALIDATION}
        ):
            return "—"
        return format_html(
            '<a class="button" href="{}">{}</a>',
            reverse("admin:draws_draw_physical_results", args=[obj.pk]),
            _("Saisir les numéros tirés"),
        )

    def physical_results_view(self, request, pk):
        draw = get_object_or_404(Draw, pk=pk)
        ready = draw.status in {Draw.Status.CLOSED, Draw.Status.PENDING_VALIDATION}
        guide = physical.pool_guide(draw) if ready else []
        errors = []
        if request.method == "POST":
            try:
                drawn = {
                    g["key"]: physical.parse_numbers(request.POST.get(f"numbers_{g['key']}", ""))
                    for g in guide
                }
                physical.submit_results(
                    draw,
                    request.user,
                    drawn,
                    pv_file=request.FILES.get("pv_file"),
                    video_url=request.POST.get("video_url", ""),
                    video_file=request.FILES.get("video_file"),
                    notes=request.POST.get("notes", ""),
                )
                self.message_user(
                    request,
                    _("Saisie enregistrée : un second administrateur doit maintenant la valider."),
                    messages.SUCCESS,
                )
                return redirect("admin:draws_draw_change", draw.pk)
            except BusinessError as exc:
                errors.append(exc.message)
            for g in guide:
                g["value"] = request.POST.get(f"numbers_{g['key']}", "")
        pending = Approval.objects.filter(
            action=physical.ACTION, object_id=str(draw.pk), status=Approval.Status.PENDING
        ).exists()
        return render(
            request,
            "admin/draws/physical_results.html",
            {
                **self.admin_site.each_context(request),
                "draw": draw,
                "guide": guide,
                "errors": errors,
                "pending": pending,
                "record": PhysicalDrawRecord.objects.filter(draw=draw).first(),
                "video_url": request.POST.get("video_url", ""),
                "notes": request.POST.get("notes", ""),
                "title": _("Résultats du tirage physique"),
            },
        )

    def get_readonly_fields(self, request, obj=None):
        always = [
            "physical_results_link",
            "status",
            "template",
            "config_hash",
            "seed_commitment",
            "drand_round",
            "pool_order",
            "published_at",
        ]
        if obj is not None and not obj.is_editable:
            # Règles figées dès l'ouverture des ventes
            return always + [
                "name",
                "sales_open_at",
                "sales_close_at",
                "draw_at",
                *Draw.CONFIG_FIELDS,
            ]
        return always

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return obj is not None and obj.status == Draw.Status.DRAFT

    def _run(self, request, queryset, func, success):
        for draw in queryset:
            try:
                func(draw)
                self.message_user(request, f"{draw} : {success}", messages.SUCCESS)
            except BusinessError as exc:
                self.message_user(request, f"{draw} : {exc.message}", messages.ERROR)
            except Exception as exc:  # noqa: BLE001 — validation du modèle
                self.message_user(request, f"{draw} : {exc}", messages.ERROR)

    @admin.action(description=_("Programmer (brouillon → programmé)"))
    def schedule_draws(self, request, queryset):
        self._run(request, queryset, lambda d: services.schedule(d, request.user), _("programmé"))

    @admin.action(description=_("Ouvrir les ventes maintenant"))
    def open_sales_now(self, request, queryset):
        self._run(
            request, queryset, lambda d: services.open_sales(d, request.user), _("ventes ouvertes")
        )

    @admin.action(description=_("Appliquer les décisions de seuil (colonne « décision »)"))
    def apply_threshold_decisions(self, request, queryset):
        def apply(draw):
            decisions = {
                p.key: p.decision
                for p in draw.pools.filter(status="below_threshold")
                if p.decision in ThresholdAction.values
            }
            services.apply_threshold_decisions(draw, decisions, request.user)

        self._run(request, queryset, apply, _("décisions appliquées"))

    @admin.action(
        description=_(
            "Demander l'annulation (motif et billets ci-dessus ; "
            "validation par un second administrateur)"
        )
    )
    def request_cancellation(self, request, queryset):
        reason = request.POST.get("reason", "")
        mode = request.POST.get("mode") or DrawCancellation.Mode.REFUND
        self._run(
            request,
            queryset,
            lambda d: services.request_cancellation(d, request.user, reason, mode),
            _("demande d'annulation envoyée pour validation"),
        )


class ReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return obj is None or request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(ReadOnlyAdmin):
    list_display = (
        "created_at",
        "reference",
        "user",
        "draw",
        "pool",
        "quantity",
        "amount",
        "status",
    )
    list_filter = ("status",)
    search_fields = ("reference", "user__phone_number")


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = ("code", "draw", "pool", "user", "order_number", "status")
    list_filter = ("status",)
    search_fields = ("code", "user__phone_number")


@admin.register(PhysicalDrawRecord)
class PhysicalDrawRecordAdmin(ReadOnlyAdmin):
    list_display = ("draw", "entered_by", "entered_at", "validated_at")


@admin.register(DrawCancellation)
class DrawCancellationAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "draw", "mode", "reason")
