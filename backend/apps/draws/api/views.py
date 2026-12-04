from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.idempotency import idempotent
from apps.core.api.pagination import DefaultCursorPagination
from apps.core.exceptions import BusinessError
from apps.draws import services
from apps.draws.models import Draw, Order, Ticket
from apps.prizes.models import Prize

from . import serializers as s

PUBLIC_STATUSES = [
    Draw.Status.SCHEDULED,
    Draw.Status.OPEN,
    Draw.Status.CLOSED,
    Draw.Status.DECISION_REQUIRED,
    Draw.Status.DRAWING,
    Draw.Status.PENDING_VALIDATION,
    Draw.Status.PUBLISHED,
    Draw.Status.CANCELLED,
]


class DrawCursorPagination(DefaultCursorPagination):
    ordering = "-draw_at"


class DrawListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = s.DrawListSerializer
    pagination_class = DrawCursorPagination

    @extend_schema(
        parameters=[
            OpenApiParameter("status", str, description="ex. open, published (séparés par ,)"),
            OpenApiParameter("geo_mode", str),
            OpenApiParameter("department", str),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Draw.objects.filter(status__in=PUBLIC_STATUSES)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        if params.get("geo_mode"):
            queryset = queryset.filter(geo_mode=params["geo_mode"])
        if params.get("department"):
            queryset = queryset.filter(pools__key=params["department"].upper()).distinct()
        return queryset


def _public_draw(public_id):
    return get_object_or_404(Draw, public_id=public_id, status__in=PUBLIC_STATUSES)


class DrawDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=s.DrawDetailSerializer)
    def get(self, request, public_id):
        return Response(s.DrawDetailSerializer(_public_draw(public_id)).data)


class DrawResultsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request, public_id):
        draw = _public_draw(public_id)
        if draw.status != Draw.Status.PUBLISHED:
            raise BusinessError(
                "results_not_published", _("Les résultats ne sont pas encore publiés."), 404
            )
        winners = draw.prizes.select_related("ticket", "pool", "user").order_by("pool__key", "rank")
        return Response(
            {
                "draw": str(draw.public_id),
                "published_at": draw.published_at,
                "winners": s.PublicWinnerSerializer(winners, many=True).data,
                "pools": s.PoolSerializer(
                    draw.pools.select_related("department").order_by("key"), many=True
                ).data,
            }
        )


class DrawProofView(APIView):
    """Engagement, listes figées et, après publication, tout ce qu'il faut pour refaire le
    calcul (`scripts/verify_draw.py`)."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request, public_id):
        draw = _public_draw(public_id)
        if draw.status == Draw.Status.PUBLISHED and hasattr(draw, "physical_record"):
            from apps.draws.physical import physical_proof

            return Response(physical_proof(draw, request))
        if (
            draw.status == Draw.Status.PUBLISHED
            and hasattr(draw, "result")
            and (draw.result.final_seed)
        ):
            return Response(s.proof_payload(draw))
        lists = [
            {
                "key": p.key,
                "sha256": p.snapshot.sha256,
                "pdf": request.build_absolute_uri(p.snapshot.pdf.url) if p.snapshot.pdf else None,
            }
            for p in draw.pools.exclude(snapshot=None).select_related("snapshot")
        ]
        return Response(
            {
                "draw": str(draw.public_id),
                "config_hash": draw.config_hash,
                "seed_commitment": draw.seed_commitment,
                "drand_round": draw.drand_round,
                "pool_order": draw.pool_order,
                "lists": lists,
            }
        )


class OrderCreateView(APIView):
    @extend_schema(request=s.OrderCreateSerializer, responses={201: s.OrderSerializer})
    @idempotent
    def post(self, request):
        serializer = s.OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order, _deposit = services.purchase(
            request.user,
            data["draw"],
            data["quantity"],
            department_code=(data.get("department") or "").upper() or None,
            payment_method=data["payment_method"],
            request=request,
        )
        return Response(s.OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = s.OrderSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)

    def get_object(self):
        order = super().get_object()
        deposit = order.deposits.order_by("-created_at").first()
        if deposit is not None and order.status == Order.Status.PENDING_PAYMENT:
            from apps.payments.services import refresh_deposit

            refresh_deposit(deposit)
            order.refresh_from_db()
        return order


class TicketCursorPagination(DefaultCursorPagination):
    ordering = "-paid_at"


class TicketListView(generics.ListAPIView):
    serializer_class = s.TicketSerializer
    pagination_class = TicketCursorPagination

    def get_queryset(self):
        queryset = Ticket.objects.filter(user=self.request.user).select_related(
            "draw", "pool", "prize"
        )
        if self.request.query_params.get("draw"):
            queryset = queryset.filter(draw__public_id=self.request.query_params["draw"])
        return queryset


class TicketDetailView(generics.RetrieveAPIView):
    serializer_class = s.TicketSerializer
    lookup_field = "code"

    def get_queryset(self):
        return Ticket.objects.filter(user=self.request.user).select_related("draw", "pool")


class PrizeCursorPagination(DefaultCursorPagination):
    ordering = "-created_at"


class PrizeListView(generics.ListAPIView):
    serializer_class = s.PrizeSerializer
    pagination_class = PrizeCursorPagination

    def get_queryset(self):
        return Prize.objects.filter(user=self.request.user).select_related("draw", "ticket", "pool")
