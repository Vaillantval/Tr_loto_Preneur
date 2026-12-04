from django.shortcuts import get_object_or_404, render

from .api.views import PUBLIC_STATUSES
from .models import Draw


def draw_list(request):
    draws = Draw.objects.filter(status__in=PUBLIC_STATUSES)
    return render(
        request,
        "draws/list.html",
        {
            "upcoming": draws.filter(
                status__in=[Draw.Status.SCHEDULED, Draw.Status.OPEN, Draw.Status.CLOSED]
            ).order_by("draw_at")[:20],
            "published": draws.filter(status=Draw.Status.PUBLISHED).order_by("-draw_at")[:20],
        },
    )


def draw_detail(request, public_id):
    draw = get_object_or_404(Draw, public_id=public_id, status__in=PUBLIC_STATUSES)
    pools = draw.pools.select_related("department").order_by("key")
    prizes = (
        draw.prizes.select_related("ticket", "pool").order_by("pool__key", "rank")
        if draw.status == Draw.Status.PUBLISHED
        else []
    )
    snapshots = [p for p in pools if hasattr(p, "snapshot")]
    record = getattr(draw, "physical_record", None)
    if record is not None and record.validated_at is None:
        record = None  # rien n'est montré avant la validation par un second administrateur
    return render(
        request,
        "draws/detail.html",
        {"draw": draw, "pools": pools, "prizes": prizes, "snapshots": snapshots, "record": record},
    )
