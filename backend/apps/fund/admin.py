from django import forms
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin, TranslationTabularInline

from apps.core.admin import AuditedAdminMixin
from apps.core.exceptions import BusinessError

from . import services
from .models import (
    Application,
    ApplicationDocument,
    Disbursement,
    EligibilityRule,
    ExcludedPerson,
    FundCall,
    ProjectFollowUp,
    ScoringCriterion,
    ScoringGrid,
    Story,
)


class ScoringCriterionInline(TranslationTabularInline):
    model = ScoringCriterion
    extra = 1


@admin.register(ScoringGrid)
class ScoringGridAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "created_at")
    inlines = [ScoringCriterionInline]


class EligibilityRuleInline(admin.TabularInline):
    model = EligibilityRule
    extra = 0


@admin.register(FundCall)
class FundCallAdmin(AuditedAdminMixin, TabbedTranslationAdmin):
    list_display = ("title", "opens_at", "closes_at", "envelope", "is_published", "nb_apps")
    list_filter = ("is_published",)
    filter_horizontal = ("departments",)
    readonly_fields = ("is_published",)
    inlines = [EligibilityRuleInline]
    actions = ["publish"]

    @admin.display(description=_("candidatures"))
    def nb_apps(self, obj):
        count = obj.applications.exclude(status=Application.Status.DRAFT).count()
        return format_html(
            '<a href="{}">{} — {}</a>',
            reverse("admin:fund_application_ranking", args=[obj.pk]),
            count,
            _("classement"),
        )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
        services.create_default_rules(obj)

    @admin.action(description=_("Publier les appels sélectionnés"))
    def publish(self, request, queryset):
        for call in queryset:
            try:
                services.publish_call(call, request.user)
            except BusinessError as exc:
                self.message_user(request, f"{call} : {exc.message}", messages.ERROR)


@admin.register(ExcludedPerson)
class ExcludedPersonAdmin(AuditedAdminMixin, admin.ModelAdmin):
    list_display = ("full_name", "phone_number", "relation", "created_at")
    search_fields = ("full_name", "phone_number")


class ApplicationDocumentInline(admin.TabularInline):
    model = ApplicationDocument
    extra = 0
    can_delete = False
    readonly_fields = ("kind", "file", "uploaded_at")

    def has_add_permission(self, request, obj=None):
        return False


class DisbursementInline(admin.TabularInline):
    model = Disbursement
    extra = 0
    can_delete = False
    fields = ("tranche", "amount", "status", "method", "recipient", "paid_at", "action")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="")
    def action(self, obj):
        if obj.status not in {Disbursement.Status.PLANNED, Disbursement.Status.FAILED}:
            return "—"
        return format_html(
            '<a class="button" href="{}">{}</a>',
            reverse("admin:fund_disbursement_request", args=[obj.pk]),
            _("Demander le versement"),
        )


class FollowUpInline(admin.StackedInline):
    model = ProjectFollowUp
    extra = 0
    can_delete = False
    readonly_fields = ("kind", "text", "jobs_created", "revenue", "author", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


class ReviewForm(forms.Form):
    eligible = forms.TypedChoiceField(
        label=_("Décision"),
        coerce=lambda v: v == "1",
        choices=[("1", _("Éligible")), ("0", _("Inéligible"))],
    )
    reason = forms.CharField(label=_("Motif"), widget=forms.Textarea(attrs={"rows": 3}))


class SelectionForm(forms.Form):
    amount = forms.DecimalField(
        label=_("Montant accordé (HTG)"), max_digits=14, decimal_places=2, min_value=1
    )
    tranches = forms.CharField(
        label=_("Tranches (HTG, séparées par des virgules)"), help_text=_("Ex. : 60000, 40000")
    )
    reason = forms.CharField(
        label=_("Motif de la sélection"), widget=forms.Textarea(attrs={"rows": 3})
    )

    def clean_tranches(self):
        try:
            return [p.strip() for p in self.cleaned_data["tranches"].split(",") if p.strip()]
        except ValueError as exc:  # pragma: no cover - garde-fou
            raise forms.ValidationError(_("Format invalide.")) from exc


class RejectForm(forms.Form):
    reason = forms.CharField(
        label=_("Motif (communiqué au candidat)"), widget=forms.Textarea(attrs={"rows": 3})
    )


class FollowUpForm(forms.Form):
    kind = forms.ChoiceField(
        label=_("Type"),
        choices=[
            (ProjectFollowUp.Kind.VISIT, ProjectFollowUp.Kind.VISIT.label),
            (ProjectFollowUp.Kind.CLOSURE, ProjectFollowUp.Kind.CLOSURE.label),
        ],
    )
    text = forms.CharField(label=_("Compte rendu"), widget=forms.Textarea(attrs={"rows": 5}))
    jobs_created = forms.IntegerField(label=_("Emplois créés (cumul)"), min_value=0, required=False)
    revenue = forms.DecimalField(
        label=_("Chiffre d'affaires du trimestre (HTG)"),
        max_digits=14,
        decimal_places=2,
        min_value=0,
        required=False,
    )


def score_form_class(application):
    fields = {
        "has_conflict": forms.BooleanField(
            label=_("Je déclare avoir un conflit d'intérêts avec ce candidat"), required=False
        )
    }
    for criterion in application.call.grid.criteria.all():
        fields[f"c{criterion.pk}"] = forms.IntegerField(
            label=f"{criterion.label} (/{criterion.max_points}, poids {criterion.weight})",
            min_value=0,
            max_value=criterion.max_points,
            required=False,
        )
        fields[f"m{criterion.pk}"] = forms.CharField(
            label=_("Commentaire"), required=False, max_length=500
        )
    return type("ScoreForm", (forms.Form,), fields)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "project_name",
        "call",
        "department",
        "sector",
        "amount_requested",
        "status",
        "total_score",
        "submitted_at",
    )
    list_filter = ("status", "call", "department", "sector")
    search_fields = ("project_name", "applicant__phone_number", "applicant__last_name")
    inlines = [ApplicationDocumentInline, DisbursementInline, FollowUpInline]
    exclude = ("eligibility_report",)
    readonly_fields = (
        "call",
        "applicant",
        "department",
        "project_name",
        "sector",
        "description",
        "budget_total",
        "amount_requested",
        "use_of_funds",
        "jobs_expected",
        "status",
        "eligibility",
        "eligibility_override",
        "total_score",
        "amount_granted",
        "submitted_at",
        "decided_at",
        "actions_links",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Contrôle d'éligibilité"))
    def eligibility(self, obj):
        if not obj.eligibility_report:
            return _("Toutes les conditions sont remplies.") if obj.submitted_at else "—"
        return format_html(
            "<ul>{}</ul>",
            format_html_join(
                "", "<li>{} : {}</li>", ((f["label"], f["message"]) for f in obj.eligibility_report)
            ),
        )

    @admin.display(description=_("Actions"))
    def actions_links(self, obj):
        links = []
        status = Application.Status
        if obj.status in {status.ELIGIBLE, status.INELIGIBLE}:
            links.append(("fund_application_review", _("Revoir l'éligibilité")))
        if obj.status in services.SCORABLE:
            links.append(("fund_application_score", _("Noter")))
        if obj.status == status.SCORED:
            links.append(("fund_application_select", _("Proposer la sélection")))
        if obj.status in {status.ELIGIBLE, status.SCORED, status.INELIGIBLE}:
            links.append(("fund_application_reject", _("Ne pas retenir")))
        if obj.status in {status.FUNDED, status.FOLLOW_UP}:
            links.append(("fund_application_follow_up", _("Ajouter une visite ou clôturer")))
        if not links:
            return "—"
        return format_html_join(
            " ",
            '<a class="button" href="{}">{}</a>',
            ((reverse(f"admin:{name}", args=[obj.pk]), label) for name, label in links),
        )

    def get_urls(self):
        views = [
            ("review", self.review_view),
            ("score", self.score_view),
            ("select", self.select_view),
            ("reject", self.reject_view),
            ("follow-up", self.follow_up_view),
        ]
        return [
            *[
                path(
                    f"<int:pk>/{name}/",
                    self.admin_site.admin_view(view),
                    name=f"fund_application_{name.replace('-', '_')}",
                )
                for name, view in views
            ],
            path(
                "ranking/<int:call_pk>/",
                self.admin_site.admin_view(self.ranking_view),
                name="fund_application_ranking",
            ),
            *super().get_urls(),
        ]

    def _form_view(self, request, pk, form_class, title, handle, intro=""):
        application = get_object_or_404(Application, pk=pk)
        form = form_class(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                message = handle(application, form.cleaned_data)
                self.message_user(request, message, messages.SUCCESS)
                return redirect("admin:fund_application_change", application.pk)
            except BusinessError as exc:
                form.add_error(None, exc.message)
        return render(
            request,
            "admin/fund/action_form.html",
            {
                **self.admin_site.each_context(request),
                "title": title,
                "form": form,
                "application": application,
                "intro": intro,
                "opts": self.model._meta,
            },
        )

    def review_view(self, request, pk):
        def handle(application, data):
            services.override_eligibility(
                application, request.user, eligible=data["eligible"], reason=data["reason"]
            )
            return _("Décision d'éligibilité enregistrée.")

        return self._form_view(request, pk, ReviewForm, _("Revue de l'éligibilité"), handle)

    def score_view(self, request, pk):
        application = get_object_or_404(Application, pk=pk)
        criteria = list(application.call.grid.criteria.all())

        def handle(application, data):
            services.declare(application, request.user, has_conflict=data["has_conflict"])
            if data["has_conflict"]:
                return _("Conflit d'intérêts déclaré : vous ne noterez pas ce dossier.")
            points = {c.pk: data[f"c{c.pk}"] for c in criteria}
            if any(v is None for v in points.values()):
                raise BusinessError("incomplete_scores", _("Notez chaque critère de la grille."))
            services.score(
                application, request.user, points, {c.pk: data[f"m{c.pk}"] for c in criteria}
            )
            return _("Notes enregistrées.")

        return self._form_view(
            request,
            pk,
            score_form_class(application),
            _("Notation du dossier"),
            handle,
            intro=_(
                "Déclarez tout lien personnel, familial ou professionnel avec le candidat "
                "avant de noter."
            ),
        )

    def select_view(self, request, pk):
        def handle(application, data):
            services.propose_selection(
                application,
                request.user,
                amount=data["amount"],
                tranches=data["tranches"],
                reason=data["reason"],
            )
            return _("Sélection proposée : un second administrateur doit la valider.")

        return self._form_view(request, pk, SelectionForm, _("Proposer la sélection"), handle)

    def reject_view(self, request, pk):
        def handle(application, data):
            services.reject_application(application, request.user, data["reason"])
            return _("Candidature marquée « non retenue ».")

        return self._form_view(request, pk, RejectForm, _("Ne pas retenir"), handle)

    def follow_up_view(self, request, pk):
        def handle(application, data):
            services.add_follow_up(
                application,
                request.user,
                kind=data["kind"],
                text=data["text"],
                jobs_created=data["jobs_created"],
                revenue=data["revenue"],
            )
            return _("Suivi enregistré.")

        return self._form_view(request, pk, FollowUpForm, _("Suivi du projet"), handle)

    def ranking_view(self, request, call_pk):
        call = get_object_or_404(FundCall, pk=call_pk)
        return render(
            request,
            "admin/fund/ranking.html",
            {
                **self.admin_site.each_context(request),
                "title": _("Classement"),
                "call": call,
                "applications": services.ranking(call),
                "opts": self.model._meta,
            },
        )


class DisbursementRequestForm(forms.Form):
    method = forms.ChoiceField(
        label=_("Méthode"), choices=[("moncash", "MonCash"), ("natcash", "NatCash")]
    )
    recipient = forms.CharField(
        label=_("Numéro du bénéficiaire"),
        max_length=11,
        required=False,
        help_text=_("Vide = numéro du compte."),
    )
    justification = forms.CharField(
        label=_("Justification (usage de la tranche précédente)"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


@admin.register(Disbursement)
class DisbursementAdmin(admin.ModelAdmin):
    list_display = ("application", "tranche", "amount", "status", "method", "paid_at")
    list_filter = ("status",)

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path(
                "<int:pk>/request/",
                self.admin_site.admin_view(self.request_view),
                name="fund_disbursement_request",
            ),
            *super().get_urls(),
        ]

    def request_view(self, request, pk):
        disbursement = get_object_or_404(Disbursement, pk=pk)
        form = DisbursementRequestForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                services.request_disbursement(disbursement, request.user, **form.cleaned_data)
                self.message_user(
                    request,
                    _("Versement demandé : un second administrateur doit le valider."),
                    messages.SUCCESS,
                )
                return redirect("admin:fund_application_change", disbursement.application_id)
            except BusinessError as exc:
                form.add_error(None, exc.message)
        return render(
            request,
            "admin/fund/action_form.html",
            {
                **self.admin_site.each_context(request),
                "form": form,
                "opts": self.model._meta,
                "title": _("Versement de la tranche %(n)s (%(amount)s HTG)")
                % {"n": disbursement.tranche, "amount": disbursement.amount},
                "application": disbursement.application,
            },
        )


@admin.register(Story)
class StoryAdmin(AuditedAdminMixin, TabbedTranslationAdmin):
    list_display = ("title", "application", "is_published", "published_at")
    list_filter = ("is_published",)
    readonly_fields = ("is_published", "published_at")
    autocomplete_fields = ("application",)
    actions = ["publish", "unpublish"]

    @admin.action(description=_("Publier (consentement écrit obligatoire)"))
    def publish(self, request, queryset):
        for story in queryset:
            try:
                services.publish_story(story, request.user)
            except BusinessError as exc:
                self.message_user(request, f"{story} : {exc.message}", messages.ERROR)

    @admin.action(description=_("Retirer de la publication"))
    def unpublish(self, request, queryset):
        queryset.update(is_published=False)
