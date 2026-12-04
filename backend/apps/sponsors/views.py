from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy

from apps.fund.models import Application, ProjectFollowUp

from . import services


class SponsorLoginView(auth_views.LoginView):
    template_name = "sponsors/login.html"
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return str(reverse_lazy("sponsors:portal"))


def _supported_projects(sponsor):
    """Projets financés relevant des appels ou départements soutenus par le sponsor."""
    contributions = sponsor.contributions.all()
    call_ids = {c.fund_call_id for c in contributions if c.fund_call_id}
    department_ids = {c.department_id for c in contributions if c.department_id}
    funded = Application.objects.filter(
        status__in=[
            Application.Status.FUNDED,
            Application.Status.FOLLOW_UP,
            Application.Status.CLOSED,
        ]
    )
    national = any(c.fund_call_id is None and c.department_id is None for c in contributions)
    if national:
        return funded
    return funded.filter(call_id__in=call_ids) | funded.filter(department_id__in=department_ids)


@login_required(login_url="sponsors:login")
def portal(request):
    sponsors = request.user.sponsors.all()
    if not sponsors:
        raise Http404
    sponsor = (
        sponsors[0]
        if "s" not in request.GET
        else get_object_or_404(sponsors, public_id=request.GET["s"])
    )
    projects = _supported_projects(sponsor).select_related("department", "call").distinct()
    reports = ProjectFollowUp.objects.filter(application__in=projects).select_related(
        "application"
    )[:30]
    return render(
        request,
        "sponsors/portal.html",
        {
            "sponsor": sponsor,
            "sponsors": sponsors,
            "contributions": sponsor.contributions.select_related("department", "fund_call"),
            "total": services.total_contributed(sponsor),
            "projects": projects,
            "reports": reports,
        },
    )
