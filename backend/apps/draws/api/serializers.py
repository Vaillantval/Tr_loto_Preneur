from django.conf import settings
from rest_framework import serializers

from apps.draws import services
from apps.draws.models import Draw, DrawPool, Order, Ticket
from apps.prizes.models import Prize


class PoolSerializer(serializers.ModelSerializer):
    department = serializers.CharField(source="department.code", allow_null=True, default=None)
    department_name = serializers.CharField(source="department.name", allow_null=True, default=None)
    tickets_sold = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display")

    class Meta:
        model = DrawPool
        fields = [
            "key",
            "department",
            "department_name",
            "status",
            "status_label",
            "winners_count",
            "prize_amount",
            "tickets_sold",
            "prize_total",
        ]

    def get_tickets_sold(self, obj) -> int:
        if obj.draw.status == Draw.Status.OPEN:
            return obj.tickets.filter(status=Ticket.Status.VALID).count()
        return obj.ticket_count


class DrawListSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    status_label = serializers.CharField(source="get_status_display")
    geo_mode_label = serializers.CharField(source="get_geo_mode_display")
    draw_mode_label = serializers.CharField(source="get_draw_mode_display")

    class Meta:
        model = Draw
        fields = [
            "id",
            "name",
            "status",
            "status_label",
            "geo_mode",
            "geo_mode_label",
            "draw_mode",
            "draw_mode_label",
            "ticket_price",
            "prize_type",
            "prize_amount",
            "prize_percent",
            "winners_count",
            "sales_open_at",
            "sales_close_at",
            "draw_at",
            "published_at",
        ]


class DrawDetailSerializer(DrawListSerializer):
    pools = serializers.SerializerMethodField()
    rules = serializers.SerializerMethodField()

    class Meta(DrawListSerializer.Meta):
        fields = [
            *DrawListSerializer.Meta.fields,
            "department_choice",
            "max_tickets_per_player",
            "min_tickets",
            "one_prize_per_player",
            "location",
            "broadcast_url",
            "witnesses",
            "physical_method",
            "config_hash",
            "seed_commitment",
            "drand_round",
            "pool_order",
            "pools",
            "rules",
        ]

    def get_pools(self, obj) -> list[dict]:
        return PoolSerializer(
            obj.pools.select_related("department").order_by("key"), many=True
        ).data

    def get_rules(self, obj) -> dict | None:
        return obj.frozen_config


class PrizeSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    draw = serializers.UUIDField(source="draw.public_id")
    draw_name = serializers.CharField(source="draw.name")
    draw_mode = serializers.CharField(source="draw.draw_mode")
    ticket = serializers.CharField(source="ticket.code")
    pool = serializers.CharField(source="pool.key")
    status_label = serializers.CharField(source="get_status_display")
    cheque = serializers.SerializerMethodField()

    class Meta:
        model = Prize
        fields = [
            "id",
            "draw",
            "draw_name",
            "draw_mode",
            "cheque",
            "ticket",
            "pool",
            "rank",
            "amount",
            "status",
            "status_label",
            "claim_deadline",
            "created_at",
        ]

    def get_cheque(self, obj) -> dict | None:
        cheque = getattr(obj, "cheque", None)
        if cheque is None:
            return None
        return {
            "bank": cheque.bank,
            "status": cheque.status,
            "status_label": cheque.get_status_display(),
            "issued_at": cheque.issued_at,
            "handed_over_at": cheque.handed_over_at,
        }


class PublicWinnerSerializer(serializers.ModelSerializer):
    ticket = serializers.CharField(source="ticket.code")
    order_number = serializers.IntegerField(source="ticket.order_number")
    pool = serializers.CharField(source="pool.key")
    player = serializers.SerializerMethodField()

    class Meta:
        model = Prize
        fields = ["pool", "rank", "order_number", "ticket", "player", "amount"]

    def get_player(self, obj) -> str:
        return services.pseudonym(obj.draw, obj.user)


class TicketSerializer(serializers.ModelSerializer):
    draw = serializers.UUIDField(source="draw.public_id")
    draw_name = serializers.CharField(source="draw.name")
    draw_at = serializers.DateTimeField(source="draw.draw_at")
    pool = serializers.CharField(source="pool.key")
    status_label = serializers.CharField(source="get_status_display")
    prize = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "code",
            "draw",
            "draw_name",
            "draw_at",
            "pool",
            "price",
            "status",
            "status_label",
            "order_number",
            "paid_at",
            "prize",
        ]

    def get_prize(self, obj) -> str | None:
        prize = getattr(obj, "prize", None)
        return str(prize.amount) if prize else None


class OrderSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    draw = serializers.UUIDField(source="draw.public_id")
    pool = serializers.CharField(source="pool.key")
    status_label = serializers.CharField(source="get_status_display")
    tickets = serializers.SlugRelatedField(many=True, read_only=True, slug_field="code")
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "reference",
            "draw",
            "pool",
            "quantity",
            "unit_price",
            "amount",
            "status",
            "status_label",
            "failure_reason",
            "tickets",
            "payment",
            "created_at",
            "paid_at",
        ]

    def get_payment(self, obj) -> dict | None:
        deposit = obj.deposits.order_by("-created_at").first()
        if deposit is None:
            return None
        return {
            "deposit": str(deposit.public_id),
            "status": deposit.status,
            "payment_url": deposit.payment_url or None,
        }


class OrderCreateSerializer(serializers.Serializer):
    draw = serializers.SlugRelatedField(slug_field="public_id", queryset=Draw.objects.all())
    quantity = serializers.IntegerField(min_value=1, max_value=1000)
    department = serializers.CharField(max_length=3, required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(
        choices=["moncash", "natcash", "kashpaw", "carte", "all"], default="all"
    )


def proof_payload(draw) -> dict:
    """Données publiques permettant de refaire le calcul (scripts/verify_draw.py)."""
    result = draw.result
    pools = services.drawable_pools(draw)
    return {
        "draw": str(draw.public_id),
        "name": draw.name,
        "config_hash": draw.config_hash,
        "config": draw.frozen_config,
        "seed_commitment": draw.seed_commitment,
        "seed_secret": result.seed_secret,
        "lists_hash": result.lists_hash,
        "final_seed": result.final_seed,
        "one_prize_per_player": draw.config()["one_prize_per_player"],
        "drand": {
            "chain_hash": settings.DRAND_CHAIN_HASH,
            "round": draw.drand_round,
            "randomness": result.drand_randomness,
            "signature": result.drand_signature,
        },
        "pools": [
            {
                "key": p.key,
                "winners_count": p.winners_count,
                "sha256": p.snapshot.sha256,
                "csv": p.snapshot.csv,
            }
            for p in pools
        ],
        "winners": result.winners,
    }
