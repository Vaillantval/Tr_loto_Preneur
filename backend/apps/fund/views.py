from django.shortcuts import get_object_or_404, render

from .models import FundCall, Story


def fund_home(request):
    calls = FundCall.objects.filter(is_published=True).prefetch_related("departments")
    return render(
        request,
        "fund/home.html",
        {"calls": calls[:20], "stories": Story.objects.filter(is_published=True)[:6]},
    )


def call_detail(request, public_id):
    call = get_object_or_404(FundCall, public_id=public_id, is_published=True)
    return render(
        request,
        "fund/call_detail.html",
        {
            "call": call,
            "criteria": call.grid.criteria.all(),
            "rules": call.rules.filter(is_active=True),
        },
    )


def story_detail(request, public_id):
    story = get_object_or_404(Story, public_id=public_id, is_published=True)
    return render(request, "fund/story_detail.html", {"story": story})
