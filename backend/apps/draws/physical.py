"""Tirage physique en direct : saisie des numéros tirés, contrôle, validation par un second
administrateur, publication. Les gains sont « déclarés » et payés par chèque."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.audit.approvals import register, request_approval
from apps.audit.models import Approval
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.uploads import validate_document, validate_video

from . import engine
from .models import Draw, DrawMode, PhysicalDrawRecord
from .services import _award, _lock, announce_results, drawable_pools

ACTION = "draw.validate_physical"

REASONS = {
    "zero": _("numéro 0"),
    "above_max": _("supérieur au nombre de billets"),
    "duplicate": _("déjà sorti"),
    "player_already_won": _("joueur déjà gagnant"),
    "extra": _("au-delà du nombre de gagnants"),
}


def pool_guide(draw) -> list[dict]:
    """Pour l'écran de saisie : nombre de billets et de chiffres à tirer par pool."""
    return [
        {
            "key": p.key,
            "label": str(p.department or _("National")),
            "tickets": p.ticket_count,
            "digits": len(str(p.ticket_count)) if p.ticket_count else 0,
            "winners": p.winners_count,
        }
        for p in drawable_pools(draw)
    ]


def evaluate_numbers(draw, drawn: dict[str, list[int]]):
    """Applique les règles aux numéros tirés (dans l'ordre) et retient les gagnants.

    Retourne (détail par pool, gagnants par pool). Même logique d'exclusion que le tirage en
    ligne : pools traités dans l'ordre publié, un seul gain par joueur si configuré.
    """
    one_prize = draw.config()["one_prize_per_player"]
    details, winners, winner_players = {}, {}, set()
    for pool in drawable_pools(draw):
        players = [row[2] for row in engine.parse_csv(pool.snapshot.csv)]
        n = len(players)
        eligible = {p for p in players if not (one_prize and p in winner_players)}
        target = min(pool.winners_count, len(eligible) if one_prize else n)
        chosen, rows = [], []
        for raw in drawn.get(pool.key, []):
            number = int(raw)
            reason = None
            if len(chosen) >= target:
                reason = "extra"
            elif number == 0:
                reason = "zero"
            elif number > n:
                reason = "above_max"
            elif number in chosen:
                reason = "duplicate"
            elif one_prize and players[number - 1] in winner_players:
                reason = "player_already_won"
            if reason is None:
                chosen.append(number)
                if one_prize:
                    winner_players.add(players[number - 1])
            rows.append({"number": number, "accepted": reason is None, "reason": reason or ""})
        if len(chosen) < target:
            raise BusinessError(
                "numbers_missing",
                _(
                    "Pool %(pool)s : %(got)s gagnant(s) valide(s) sur %(want)s. Continuez le "
                    "tirage et saisissez les numéros suivants."
                )
                % {"pool": pool.key, "got": len(chosen), "want": target},
                details={"pool": pool.key, "rows": rows},
            )
        details[pool.key] = rows
        winners[pool.key] = chosen
    return details, winners


def parse_numbers(text: str) -> list[int]:
    """« 12, 7 ; 31 » → [12, 7, 31]."""
    cleaned = text.replace(",", " ").replace(";", " ").split()
    try:
        return [int(token) for token in cleaned]
    except ValueError as exc:
        raise BusinessError(
            "invalid_numbers", _("Saisissez uniquement des numéros séparés par des virgules.")
        ) from exc


def submit_results(
    draw,
    user,
    drawn: dict[str, list[int]],
    *,
    pv_file,
    video_url="",
    video_file=None,
    notes="",
    now=None,
) -> PhysicalDrawRecord:
    """Premier administrateur : saisit les numéros et le PV ; une validation est demandée."""
    now = now or timezone.now()
    if draw.draw_mode != DrawMode.PHYSICAL:
        raise BusinessError("not_physical", _("Ce tirage n'est pas un tirage physique."))
    if draw.status not in {Draw.Status.CLOSED, Draw.Status.PENDING_VALIDATION}:
        raise BusinessError(
            "not_ready",
            _(
                "Les ventes doivent être clôturées et les décisions "
                "de seuil prises avant la saisie."
            ),
        )
    if now < draw.draw_at:
        raise BusinessError("too_early", _("Le tirage n'a pas encore eu lieu."))
    if not pv_file:
        raise BusinessError("pv_required", _("Le procès-verbal signé est obligatoire."))
    _check_file(pv_file, validate_document)
    if video_file:
        _check_file(video_file, validate_video)
    if Approval.objects.filter(
        action=ACTION, object_id=str(draw.pk), status=Approval.Status.PENDING
    ).exists():
        raise BusinessError(
            "approval_pending",
            _("Une saisie attend déjà la validation d'un second administrateur."),
            409,
        )
    details, winners = evaluate_numbers(draw, drawn)
    with transaction.atomic():
        draw = _lock(draw)
        record_obj, _created = PhysicalDrawRecord.objects.update_or_create(
            draw=draw,
            defaults={
                "drawn_numbers": details,
                "winners": winners,
                "video_url": video_url,
                "notes": notes,
                "entered_by": user,
                "approval": None,
                "validated_at": None,
            },
        )
        record_obj.pv_file.save(f"{draw.public_id}-pv.{_extension(pv_file)}", pv_file, save=False)
        if video_file:
            record_obj.video_file.save(
                f"{draw.public_id}.{_extension(video_file)}", video_file, save=False
            )
        record_obj.save()
        if draw.status != Draw.Status.PENDING_VALIDATION:
            draw.status = Draw.Status.PENDING_VALIDATION
            draw.save(update_fields=["status", "updated_at"])
        approval = request_approval(
            ACTION,
            draw,
            requested_by=user,
            reason=str(_("Résultats du tirage physique saisis.")),
            payload={"winners": winners},
        )
        record_obj.approval = approval
        record_obj.save(update_fields=["approval"])
    record(
        "draw.physical_results_entered",
        obj=draw,
        actor=user,
        after={"drawn": details, "winners": winners},
    )
    return record_obj


def _check_file(file, validator):
    try:
        validator(file)
    except DjangoValidationError as exc:
        raise BusinessError("invalid_file", exc.messages[0]) from exc


def _extension(file) -> str:
    name = getattr(file, "name", "") or ""
    return name.rsplit(".", 1)[-1].lower() if "." in name else "bin"


@register(ACTION)
def _validate(approval, draw):
    """Second administrateur : publie les résultats saisis et déclare les gains."""
    draw = _lock(draw)
    record_obj = draw.physical_record
    if draw.status != Draw.Status.PENDING_VALIDATION or record_obj.approval_id != approval.pk:
        raise BusinessError(
            "stale_results", _("Ces résultats ont été remplacés par une saisie plus récente.")
        )
    pools = drawable_pools(draw)
    _award(draw, pools, record_obj.winners, credit=False)
    record_obj.pv_file.open("rb")
    try:
        record_obj.pv_public.save(
            record_obj.pv_file.name.rsplit("/", 1)[-1],
            ContentFile(record_obj.pv_file.read()),
            save=False,
        )
    finally:
        record_obj.pv_file.close()
    record_obj.validated_at = timezone.now()
    record_obj.save()
    result = draw.result
    result.winners = record_obj.winners
    result.computed_at = record_obj.validated_at
    result.save(update_fields=["winners", "computed_at"])
    draw.status = Draw.Status.PUBLISHED
    draw.published_at = record_obj.validated_at
    draw.save(update_fields=["status", "published_at", "updated_at"])
    announce_results(draw)


def physical_proof(draw, request=None) -> dict:
    record_obj = draw.physical_record

    def url(field):
        if not field:
            return None
        return request.build_absolute_uri(field.url) if request else field.url

    return {
        "draw": str(draw.public_id),
        "name": draw.name,
        "draw_mode": DrawMode.PHYSICAL,
        "config_hash": draw.config_hash,
        "config": draw.frozen_config,
        "location": draw.location,
        "witnesses": draw.witnesses,
        "method": draw.physical_method,
        "broadcast_url": draw.broadcast_url or None,
        "pools": [
            {
                "key": p.key,
                "sha256": p.snapshot.sha256,
                "csv": p.snapshot.csv,
                "pdf": url(p.snapshot.pdf),
                "winners_count": p.winners_count,
            }
            for p in drawable_pools(draw)
        ],
        "drawn_numbers": record_obj.drawn_numbers,
        "winners": record_obj.winners,
        "pv": url(record_obj.pv_public),
        "video_url": record_obj.video_url or None,
        "video": url(record_obj.video_file),
        "validated_at": record_obj.validated_at,
    }
