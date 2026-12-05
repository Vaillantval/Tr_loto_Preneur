from celery import shared_task
from django.utils.translation import gettext_noop

from .channels import TransientError


@shared_task
def deliver_notification(notification_id: int):
    """Envoie une notification ; en cas d'échec temporaire, se reprogramme (1, 2, 4, 8 min).

    Le compteur de tentatives est en base : la 5e tentative échouée marque la notification
    « échouée » (voir `services.deliver`)."""
    from .models import Notification
    from .services import deliver

    notification = Notification.objects.select_related("user").filter(pk=notification_id).first()
    if notification is None:
        return None
    try:
        return deliver(notification).status
    except TransientError:
        deliver_notification.apply_async(
            (notification_id,), countdown=60 * 2 ** (notification.attempts - 1)
        )
        return "retry"


@shared_task
def notify_draw_results(draw_id: int):
    """Résultats publiés : prévient les participants (les gagnants reçoivent « gain »)."""
    from apps.draws.models import Draw, Ticket

    from .services import notify_many

    draw = Draw.objects.get(pk=draw_id)
    winners = set(
        Ticket.objects.filter(draw=draw, status=Ticket.Status.WINNER).values_list(
            "user_id", flat=True
        )
    )
    users = draw.tickets.exclude(user_id__in=winners).values_list("user", flat=True).distinct()
    from django.contrib.auth import get_user_model

    players = get_user_model().objects.filter(pk__in=users)
    return notify_many(
        "draw.results",
        players,
        {"draw": draw.name},
        data={"draw": str(draw.public_id), "route": f"/draws/{draw.public_id}/results"},
    )


@shared_task
def notify_users(event: str, user_ids: list[int], context: dict, data: dict | None = None):
    """Notification de masse (annulation, décision sur seuil) hors de la transaction métier."""
    from django.contrib.auth import get_user_model

    from .services import notify_many

    users = get_user_model().objects.filter(pk__in=user_ids)
    return notify_many(event, users, context, data=data)


@shared_task
def notify_draw_cancelled(draw_id: int, user_ids: list[int], mode: str, reason: str):
    from django.contrib.auth import get_user_model
    from django.utils.translation import gettext_noop

    from apps.draws.models import Draw

    from .services import Text, notify_many

    draw = Draw.objects.get(pk=draw_id)
    outcome = (
        Text(gettext_noop("reportés au tirage suivant"))
        if mode == "carry_over"
        else Text(gettext_noop("remboursés dans votre LotoWallet"))
    )
    users = get_user_model().objects.filter(pk__in=user_ids)
    return notify_many(
        "draw.cancelled",
        users,
        {"draw": draw.name, "reason": reason, "outcome": outcome},
        data={"draw": str(draw.public_id), "route": "/tickets"},
    )


DECISIONS = {
    "maintain": gettext_noop("tirage maintenu"),
    "cancel_refund": gettext_noop("billets remboursés dans votre LotoWallet"),
    "carry_over": gettext_noop("billets reportés au tirage suivant"),
    "merge_national": gettext_noop("billets regroupés dans le tirage national"),
}


@shared_task
def notify_threshold_decisions(draw_id: int, applied: dict, pool_users: dict):
    """Seuil non atteint : chaque joueur concerné apprend la décision pour son pool."""
    from django.contrib.auth import get_user_model

    from apps.draws.models import Draw

    from .services import Text, notify_many

    draw = Draw.objects.get(pk=draw_id)
    count = 0
    for key, action in applied.items():
        users = get_user_model().objects.filter(pk__in=pool_users.get(key, []))
        count += notify_many(
            "draw.decision",
            users,
            {"draw": draw.name, "decision": Text(DECISIONS.get(action, action))},
            data={"draw": str(draw.public_id), "route": f"/draws/{draw.public_id}"},
        )
    return count
