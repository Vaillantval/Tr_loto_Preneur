"""Cycle de vie d'un tirage : programmation, ouverture (configuration figée et engagement),
achat, clôture (listes figées et seuils), tirage en ligne vérifiable, annulation."""

import hashlib
import json
import logging
import secrets
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounting.services import allocate_order, reverse_allocation
from apps.accounts.services import terms_up_to_date
from apps.audit.approvals import register, request_approval
from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.models import Department
from apps.notifications import services as notifier
from apps.notifications.services import htg, notify
from apps.prizes import services as prizes
from apps.wallet import services as wallet

from . import drand, engine
from .models import (
    DepartmentChoice,
    Draw,
    DrawCancellation,
    DrawMode,
    DrawPool,
    DrawResult,
    DrawSnapshot,
    GeoMode,
    Order,
    PrizeType,
    ThresholdAction,
    Ticket,
)
from .pdf import snapshot_pdf

logger = logging.getLogger(__name__)

NATIONAL_KEY = "NATIONAL"
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # base32 Crockford, sans I L O U
CENT = Decimal("0.01")


def _json_default(value):
    if isinstance(value, Decimal | datetime):
        return str(value) if isinstance(value, Decimal) else value.isoformat()
    raise TypeError(type(value))


def canonical_json(data) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=_json_default)


def config_snapshot(draw) -> dict:
    config = {field: getattr(draw, field) for field in Draw.CONFIG_FIELDS}
    config.update(
        name=draw.name,
        sales_open_at=draw.sales_open_at,
        sales_close_at=draw.sales_close_at,
        draw_at=draw.draw_at,
    )
    return json.loads(canonical_json(config))


def _lock(draw) -> Draw:
    return Draw.objects.select_for_update().get(pk=draw.pk)


# --- Programmation ---------------------------------------------------------------------------


def schedule(draw, user) -> Draw:
    if draw.status != Draw.Status.DRAFT:
        raise BusinessError("not_draft", _("Seul un brouillon peut être programmé."))
    draw.full_clean()
    draw.status = Draw.Status.SCHEDULED
    draw.save(update_fields=["status", "updated_at"])
    record("draw.scheduled", obj=draw, actor=user, after=config_snapshot(draw))
    return draw


def _local_dt(date, time):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime.combine(date, time), tz)


def generate_from_template(template, now=None) -> list[Draw]:
    """Crée (programmés) les tirages du modèle dont les ventes ouvrent dans les 7 jours."""
    now = now or timezone.now()
    created = []
    today = timezone.localtime(now).date()
    for offset in range(template.open_days_before + 8):
        day = today + timedelta(days=offset)
        if day.weekday() != template.weekday:
            continue
        draw_at = _local_dt(day, template.draw_time)
        sales_open_at = draw_at - timedelta(days=template.open_days_before)
        if draw_at <= now or sales_open_at > now + timedelta(days=7):
            continue
        if Draw.objects.filter(template=template, draw_at=draw_at).exists():
            continue
        draw = Draw(
            template=template,
            status=Draw.Status.SCHEDULED,
            name=f"{template.name} — {timezone.localtime(draw_at):%d/%m/%Y}",
            draw_at=draw_at,
            sales_close_at=draw_at - timedelta(minutes=template.close_minutes_before),
            sales_open_at=max(sales_open_at, now),
            **{field: getattr(template, field) for field in Draw.CONFIG_FIELDS},
        )
        draw.full_clean(exclude=["template"])
        draw.save()
        created.append(draw)
    return created


# --- Ouverture des ventes --------------------------------------------------------------------


def open_sales(draw, user=None) -> Draw:
    with transaction.atomic():
        draw = _lock(draw)
        if draw.status != Draw.Status.SCHEDULED:
            raise BusinessError("not_scheduled", _("Le tirage n'est pas programmé."))
        draw.full_clean()
        config = config_snapshot(draw)
        if draw.geo_mode == GeoMode.DEPARTMENTAL:
            keys = []
            for department in Department.objects.filter(is_active=True).order_by("order"):
                DrawPool.objects.create(
                    draw=draw,
                    department=department,
                    key=department.code,
                    winners_count=draw.winners_count,
                    prize_amount=draw.prize_amount,
                )
                keys.append(department.code)
        else:
            DrawPool.objects.create(
                draw=draw,
                key=NATIONAL_KEY,
                winners_count=draw.winners_count,
                prize_amount=draw.prize_amount,
            )
            keys = [NATIONAL_KEY]
        secret = secrets.token_hex(32)
        DrawResult.objects.create(draw=draw, seed_secret=secret)
        draw.frozen_config = config
        draw.config_hash = engine.sha256_hex(canonical_json(config))
        draw.seed_commitment = engine.commitment(secret)
        draw.drand_round = drand.round_at(draw.draw_at)
        draw.pool_order = keys
        draw.status = Draw.Status.OPEN
        draw.save()
    record(
        "draw.sales_opened",
        obj=draw,
        actor=user,
        after={
            "config_hash": draw.config_hash,
            "seed_commitment": draw.seed_commitment,
            "drand_round": draw.drand_round,
        },
    )
    return draw


# --- Achat ------------------------------------------------------------------------------------


def _ticket_code(draw, pool) -> str:
    year, week, _weekday = timezone.localtime(draw.draw_at).isocalendar()
    suffix = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    return f"LP-{year}W{week:02d}-{pool.key[:3]}-{suffix}"


def _pool_for(draw, user, department_code):
    config = draw.config()
    if config["geo_mode"] == GeoMode.NATIONAL:
        return draw.pools.get(key=NATIONAL_KEY)
    if config["department_choice"] == DepartmentChoice.RESIDENCE:
        if not user.department_id:
            raise BusinessError(
                "department_required",
                _("Indiquez votre département de résidence dans votre profil."),
            )
        code = user.department.code
    else:
        if not department_code:
            raise BusinessError("department_required", _("Choisissez un département."))
        code = department_code
    pool = draw.pools.filter(key=code, status=DrawPool.Status.ACTIVE).first()
    if pool is None:
        raise BusinessError(
            "department_unavailable", _("Ce département ne participe pas à ce tirage.")
        )
    return pool


def _check_can_buy(draw, user, quantity):
    if draw.status != Draw.Status.OPEN or timezone.now() >= draw.sales_close_at:
        raise BusinessError("sales_closed", _("Les ventes de ce tirage sont fermées."))
    if user.is_self_excluded:
        raise BusinessError("self_excluded", _("Votre compte est en auto-exclusion."), 403)
    if not terms_up_to_date(user):
        raise BusinessError(
            "terms_required", _("Acceptez la dernière version des conditions et du règlement.")
        )
    owned = Ticket.objects.filter(draw=draw, user=user, status=Ticket.Status.VALID).count()
    if owned + quantity > draw.config()["max_tickets_per_player"]:
        raise BusinessError(
            "ticket_limit",
            _("Limite de %(max)s billets par joueur atteinte.")
            % {"max": draw.config()["max_tickets_per_player"]},
        )


def purchase(user, draw, quantity, *, department_code=None, payment_method="all", request=None):
    """Crée une commande. Payée tout de suite si le solde suffit ; sinon un dépôt du montant
    manquant est créé et les billets sont émis à sa confirmation. Retourne (commande, dépôt)."""
    from apps.core.models import PlatformSettings
    from apps.payments.services import create_deposit

    if quantity < 1:
        raise BusinessError("invalid_quantity", _("Quantité invalide."))
    _check_can_buy(draw, user, quantity)
    pool = _pool_for(draw, user, department_code)
    price = Decimal(draw.config()["ticket_price"])
    order = Order.objects.create(
        reference=f"ORD-{secrets.token_hex(10).upper()}",
        user=user,
        draw=draw,
        pool=pool,
        quantity=quantity,
        unit_price=price,
        amount=price * quantity,
    )
    missing = order.amount - wallet.balances(user).spendable
    if missing <= 0:
        return pay_order(order), None
    amount = max(missing, PlatformSettings.load().deposit_min)
    deposit = create_deposit(user, amount, payment_method, request=request)
    deposit.order = order
    deposit.save(update_fields=["order"])
    return order, deposit


def pay_order(order) -> Order:
    with transaction.atomic():
        order = Order.objects.select_for_update().select_related("draw", "pool").get(pk=order.pk)
        if order.status != Order.Status.PENDING_PAYMENT:
            return order
        draw = _lock(order.draw)
        _check_can_buy(draw, order.user, order.quantity)
        entry = wallet.debit_purchase(
            order.user, order.amount, order.reference, metadata={"order": order.reference}
        )
        now = timezone.now()
        for _i in range(order.quantity):
            while True:
                code = _ticket_code(draw, order.pool)
                if not Ticket.objects.filter(code=code).exists():
                    break
            Ticket.objects.create(
                code=code,
                draw=draw,
                pool=order.pool,
                order=order,
                user=order.user,
                price=order.unit_price,
                paid_at=now,
            )
        config = draw.config()
        prize_pct = (
            Decimal(config["prize_percent"]) if config["prize_type"] == PrizeType.PERCENT else None
        )
        allocate_order(order, prize_pct=prize_pct)
        order.purchase_entry = entry
        order.status = Order.Status.PAID
        order.paid_at = now
        order.save()
        notify(
            "order.paid",
            order.user,
            {
                "quantity": order.quantity,
                "draw": draw.name,
                "amount": htg(order.amount),
                "codes": "\n".join(order.tickets.values_list("code", flat=True)),
            },
            data={"route": "/tickets", "draw": str(draw.public_id)},
        )
    return order


def on_deposit_confirmed(deposit):
    """Appelé par les paiements : émet les billets d'une commande en attente de ce dépôt."""
    order = deposit.order
    if order is None or order.status != Order.Status.PENDING_PAYMENT:
        return order
    try:
        return pay_order(order)
    except BusinessError as exc:
        Order.objects.filter(pk=order.pk).update(
            status=Order.Status.FAILED, failure_reason=str(exc.message)[:255]
        )
        return Order.objects.get(pk=order.pk)


# --- Clôture ----------------------------------------------------------------------------------


def pseudonym(draw, user) -> str:
    return hashlib.sha256(f"{draw.public_id}:{user.public_id}".encode()).hexdigest()[:12]


def _snapshot_pool(draw, pool):
    tickets = list(
        pool.tickets.filter(status=Ticket.Status.VALID)
        .select_related("user")
        .order_by("paid_at", "code")
    )
    Ticket.objects.filter(pk__in=[t.pk for t in tickets]).update(order_number=None)
    rows = []
    for number, ticket in enumerate(tickets, start=1):
        ticket.order_number = number
        ticket.save(update_fields=["order_number"])
        rows.append((number, ticket.code, pseudonym(draw, ticket.user)))
    csv_text = engine.canonical_csv(rows)
    sha = engine.sha256_hex(csv_text)
    DrawSnapshot.objects.filter(pool=pool).delete()
    snapshot = DrawSnapshot.objects.create(pool=pool, csv=csv_text, sha256=sha)
    # Le PDF est une mise en forme de la liste (l'empreinte porte sur le CSV) : il est produit
    # par la file « files », exécutée là où se trouve le stockage des fichiers (volume).
    from .tasks import render_snapshot_pdf as render_task

    snapshot_id = snapshot.pk
    notifier.after_commit(lambda: render_task.delay(snapshot_id))
    pool.ticket_count = len(rows)
    pool.sales_total = sum((t.price for t in tickets), Decimal("0"))
    pool.save(update_fields=["ticket_count", "sales_total"])
    return snapshot


def render_snapshot_pdf(snapshot) -> DrawSnapshot:
    """PDF publié de la liste figée ; sans effet s'il existe déjà (tâche rejouable)."""
    if snapshot.pdf:
        return snapshot
    pool = snapshot.pool
    draw = pool.draw
    rows = engine.parse_csv(snapshot.csv)
    pdf = snapshot_pdf(
        title=f"{draw.name} — {pool.department or 'National'}",
        subtitle=f"Liste figée à la clôture des ventes ({len(rows)} billets)",
        sha256=snapshot.sha256,
        rows=rows,
    )
    snapshot.pdf.save(f"{draw.public_id}-{pool.key}.pdf", ContentFile(pdf), save=True)
    return snapshot


def close_sales(draw) -> Draw:
    with transaction.atomic():
        draw = _lock(draw)
        if draw.status != Draw.Status.OPEN:
            raise BusinessError("not_open", _("Les ventes ne sont pas ouvertes."))
        draw.orders.filter(status=Order.Status.PENDING_PAYMENT).update(
            status=Order.Status.FAILED, failure_reason="Ventes clôturées avant le paiement."
        )
        config = draw.config()
        below = []
        for pool in draw.pools.filter(status=DrawPool.Status.ACTIVE):
            _snapshot_pool(draw, pool)
            if config["min_tickets"] and pool.ticket_count < config["min_tickets"]:
                pool.status = DrawPool.Status.BELOW_THRESHOLD
                pool.decision = config["below_threshold_action"]
                pool.save(update_fields=["status", "decision"])
                below.append(pool.key)
        draw.status = Draw.Status.DECISION_REQUIRED if below else Draw.Status.CLOSED
        draw.save(update_fields=["status", "updated_at"])
    record(
        "draw.sales_closed",
        obj=draw,
        after={
            "pools": {
                p.key: {"tickets": p.ticket_count, "sha256": p.snapshot.sha256}
                for p in draw.pools.exclude(snapshot=None).select_related("snapshot")
            },
            "below_threshold": below,
        },
    )
    return draw


def _next_open_draw(draw):
    candidates = Draw.objects.filter(
        status=Draw.Status.OPEN, draw_at__gt=draw.draw_at, geo_mode=draw.geo_mode
    ).exclude(pk=draw.pk)
    if draw.template_id:
        candidates = candidates.filter(template_id=draw.template_id)
    return candidates.order_by("draw_at").first()


def _move_tickets(tickets, target_draw, source_draw):
    for ticket in tickets:
        key = ticket.pool.key if target_draw.geo_mode == GeoMode.DEPARTMENTAL else NATIONAL_KEY
        target_pool = target_draw.pools.get(key=key)
        ticket.draw = target_draw
        ticket.pool = target_pool
        ticket.order_number = None
        ticket.carried_from = source_draw
        ticket.save(update_fields=["draw", "pool", "order_number", "carried_from"])


def refund_order(order, reason="") -> Order:
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != Order.Status.PAID:
            return order
        if hasattr(order, "allocation"):
            reverse_allocation(order.allocation)
        order.refund_entry = wallet.refund(
            order.user,
            order.amount,
            f"{order.reference}-REFUND",
            metadata={"order": order.reference, "reason": reason},
        )
        order.tickets.filter(status=Ticket.Status.VALID).update(status=Ticket.Status.REFUNDED)
        order.status = Order.Status.REFUNDED
        order.failure_reason = reason[:255]
        order.save()
    return order


def apply_threshold_decisions(draw, decisions: dict, user) -> Draw:
    """Décisions de l'admin pour les pools sous le seuil : {clé du pool: action}."""
    with transaction.atomic():
        draw = _lock(draw)
        if draw.status != Draw.Status.DECISION_REQUIRED:
            raise BusinessError("no_decision_required", _("Aucune décision n'est attendue."))
        pools = list(draw.pools.filter(status=DrawPool.Status.BELOW_THRESHOLD))
        applied = {}
        pool_users = {}
        merged = []
        for pool in pools:
            action = decisions.get(pool.key) or pool.decision
            if action not in ThresholdAction.values:
                raise BusinessError("invalid_decision", _("Décision invalide."))
            tickets = list(pool.tickets.filter(status=Ticket.Status.VALID).select_related("pool"))
            pool_users[pool.key] = sorted({t.user_id for t in tickets})
            if action == ThresholdAction.MAINTAIN:
                pool.status = DrawPool.Status.ACTIVE
            elif action == ThresholdAction.CANCEL_REFUND:
                for order in Order.objects.filter(tickets__in=tickets).distinct():
                    refund_order(order, "Seuil minimum non atteint")
                pool.status = DrawPool.Status.CANCELLED
            elif action == ThresholdAction.CARRY_OVER:
                target = _next_open_draw(draw)
                if target is None:
                    raise BusinessError(
                        "no_next_draw", _("Aucun tirage suivant ouvert pour reporter les billets.")
                    )
                _move_tickets(tickets, target, draw)
                pool.status = DrawPool.Status.CARRIED_OVER
            else:  # regroupement national
                merged.append((pool, tickets))
                pool.status = DrawPool.Status.MERGED
            pool.decision = action
            pool.save(update_fields=["status", "decision"])
            applied[pool.key] = action
        if merged:
            national, _created = DrawPool.objects.get_or_create(
                draw=draw,
                key=NATIONAL_KEY,
                defaults={"winners_count": 0, "prize_amount": Decimal("0")},
            )
            for pool, tickets in merged:
                national.winners_count += pool.winners_count
                national.prize_amount = (national.prize_amount or 0) + (pool.prize_amount or 0)
                Ticket.objects.filter(pk__in=[t.pk for t in tickets]).update(
                    pool=national, order_number=None
                )
            if draw.prize_type == PrizeType.PERCENT:
                national.prize_amount = None
            national.save()
            _snapshot_pool(draw, national)
            if NATIONAL_KEY not in draw.pool_order:
                draw.pool_order = [*draw.pool_order, NATIONAL_KEY]
        draw.status = Draw.Status.CLOSED
        draw.save(update_fields=["status", "pool_order", "updated_at"])
    record("draw.threshold_decided", obj=draw, actor=user, after=applied)
    from apps.notifications.tasks import notify_threshold_decisions

    notifier.after_commit(lambda: notify_threshold_decisions.delay(draw.pk, applied, pool_users))
    return draw


# --- Tirage en ligne --------------------------------------------------------------------------


def drawable_pools(draw):
    pools = {
        p.key: p
        for p in draw.pools.filter(
            status__in=[DrawPool.Status.ACTIVE, DrawPool.Status.DRAWN]
        ).select_related("snapshot", "department")
    }
    return [pools[key] for key in draw.pool_order if key in pools]


def pool_prize_total(draw, pool) -> Decimal:
    config = draw.config()
    if config["prize_type"] == PrizeType.FIXED:
        return Decimal(pool.prize_amount or 0)
    return (pool.sales_total * Decimal(config["prize_percent"]) / 100).quantize(CENT, ROUND_HALF_UP)


def run_online_draw(draw, now=None) -> Draw:
    now = now or timezone.now()
    if draw.status != Draw.Status.CLOSED or draw.draw_mode != DrawMode.ONLINE:
        raise BusinessError("not_drawable", _("Ce tirage ne peut pas être tiré maintenant."))
    if now < draw.draw_at or now.timestamp() < drand.round_time(draw.drand_round):
        return draw
    try:
        beacon = drand.fetch(draw.drand_round)
    except drand.DrandUnavailable as exc:
        late = now - draw.draw_at > timedelta(minutes=settings.DRAND_ALERT_AFTER_MINUTES)
        if late and draw.alerted_at is None:
            Draw.objects.filter(pk=draw.pk).update(alerted_at=now)
            record("draw.drand_unavailable", obj=draw, reason=str(exc)[:500])
        logger.warning("drand indisponible pour %s : %s", draw, exc)
        return draw

    with transaction.atomic():
        draw = _lock(draw)
        if draw.status != Draw.Status.CLOSED:
            return draw
        result = draw.result
        pools = drawable_pools(draw)
        result.lists_hash = engine.combined_hash([p.snapshot.sha256 for p in pools])
        result.drand_randomness = beacon.randomness
        result.drand_signature = beacon.signature
        result.final_seed = engine.final_seed(
            result.seed_secret, beacon.randomness, result.lists_hash
        )
        config = draw.config()
        winners = engine.select_winners(
            result.final_seed,
            [
                {
                    "key": p.key,
                    "winners": p.winners_count,
                    "players": [row[2] for row in engine.parse_csv(p.snapshot.csv)],
                }
                for p in pools
            ],
            one_prize_per_player=config["one_prize_per_player"],
        )
        result.winners = winners
        result.computed_at = now
        result.save()
        _award(draw, pools, winners, credit=True)
        draw.status = Draw.Status.PUBLISHED
        draw.published_at = now
        draw.save(update_fields=["status", "published_at", "updated_at"])
    record("draw.published", obj=draw, after={"final_seed": result.final_seed, "winners": winners})
    announce_results(draw)
    return draw


def announce_results(draw):
    """Après publication : les participants non gagnants sont prévenus (tâche Celery)."""
    from apps.notifications.tasks import notify_draw_results

    notifier.after_commit(lambda: notify_draw_results.delay(draw.pk))


def _award(draw, pools, winners: dict, *, credit: bool):
    for pool in pools:
        numbers = winners.get(pool.key, [])
        by_number = {
            t.order_number: t
            for t in pool.tickets.filter(status=Ticket.Status.VALID).select_related("user")
        }
        winning = [by_number[n] for n in numbers]
        total = pool_prize_total(draw, pool) if winning else Decimal("0")
        prizes.award_pool(draw, pool, winning, total, credit=credit)
        pool.tickets.filter(status=Ticket.Status.VALID, order_number__in=numbers).update(
            status=Ticket.Status.WINNER
        )
        pool.tickets.filter(status=Ticket.Status.VALID).update(status=Ticket.Status.LOSER)
        pool.prize_total = total
        pool.status = DrawPool.Status.DRAWN
        pool.save(update_fields=["prize_total", "status"])


# --- Annulation (double validation) ----------------------------------------------------------


def request_cancellation(draw, user, reason, mode=DrawCancellation.Mode.REFUND):
    if draw.status in {Draw.Status.PUBLISHED, Draw.Status.CANCELLED}:
        raise BusinessError("not_cancellable", _("Ce tirage ne peut plus être annulé."))
    if mode not in DrawCancellation.Mode.values:
        raise BusinessError("invalid_mode", _("Mode d'annulation invalide."))
    return request_approval(
        "draw.cancel", draw, requested_by=user, reason=reason, payload={"mode": mode}
    )


@register("draw.cancel")
def _execute_cancellation(approval, draw):
    draw = _lock(draw)
    if draw.status in {Draw.Status.PUBLISHED, Draw.Status.CANCELLED}:
        raise BusinessError("not_cancellable", _("Ce tirage ne peut plus être annulé."))
    mode = approval.payload.get("mode", DrawCancellation.Mode.REFUND)
    players = sorted(
        set(draw.orders.filter(status=Order.Status.PAID).values_list("user_id", flat=True))
    )
    draw.orders.filter(status=Order.Status.PENDING_PAYMENT).update(
        status=Order.Status.FAILED, failure_reason="Tirage annulé."
    )
    if mode == DrawCancellation.Mode.CARRY_OVER:
        target = _next_open_draw(draw)
        if target is None:
            raise BusinessError(
                "no_next_draw", _("Aucun tirage suivant ouvert pour reporter les billets.")
            )
        _move_tickets(
            list(draw.tickets.filter(status=Ticket.Status.VALID).select_related("pool")),
            target,
            draw,
        )
    else:
        for order in draw.orders.filter(status=Order.Status.PAID):
            refund_order(order, f"Tirage annulé : {approval.reason}")
    draw.pools.exclude(status=DrawPool.Status.DRAWN).update(status=DrawPool.Status.CANCELLED)
    draw.status = Draw.Status.CANCELLED
    draw.save(update_fields=["status", "updated_at"])
    DrawCancellation.objects.create(draw=draw, reason=approval.reason, mode=mode, approval=approval)
    from apps.notifications.tasks import notify_draw_cancelled

    notifier.after_commit(
        lambda: notify_draw_cancelled.delay(draw.pk, players, mode, approval.reason)
    )


# --- Tâche périodique -------------------------------------------------------------------------


def tick(now=None) -> dict:
    """Exécutée chaque minute : ouvre, clôture et tire les tirages échus."""
    now = now or timezone.now()
    done = {"opened": 0, "closed": 0, "drawn": 0}
    for draw in Draw.objects.filter(status=Draw.Status.SCHEDULED, sales_open_at__lte=now):
        try:
            open_sales(draw)
            done["opened"] += 1
        except Exception:  # noqa: BLE001 — un tirage en erreur ne bloque pas les autres
            logger.exception("Ouverture impossible : %s", draw)
    for draw in Draw.objects.filter(status=Draw.Status.OPEN, sales_close_at__lte=now):
        try:
            close_sales(draw)
            done["closed"] += 1
        except Exception:  # noqa: BLE001
            logger.exception("Clôture impossible : %s", draw)
    for draw in Draw.objects.filter(
        status=Draw.Status.CLOSED, draw_mode=DrawMode.ONLINE, draw_at__lte=now
    ):
        try:
            if run_online_draw(draw, now).status == Draw.Status.PUBLISHED:
                done["drawn"] += 1
        except Exception:  # noqa: BLE001
            logger.exception("Tirage impossible : %s", draw)
    return done
