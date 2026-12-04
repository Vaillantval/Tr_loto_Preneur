from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.idempotency import idempotent
from apps.core.api.pagination import DefaultCursorPagination
from apps.core.api.throttling import ScopedThrottle
from apps.payments import services
from apps.payments.models import WITHDRAWAL_METHOD_CHOICES, Deposit, Withdrawal

AMOUNT = {"max_digits": 14, "decimal_places": 2, "min_value": 1}


class DepositCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT)
    method = serializers.ChoiceField(choices=Deposit.Method.choices)


class DepositSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    status_label = serializers.CharField(source="get_status_display")

    class Meta:
        model = Deposit
        fields = [
            "id",
            "reference",
            "amount",
            "method",
            "status",
            "status_label",
            "payment_url",
            "created_at",
            "confirmed_at",
        ]


class WithdrawalQuoteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT)
    method = serializers.ChoiceField(choices=WITHDRAWAL_METHOD_CHOICES)


class WithdrawalCreateSerializer(WithdrawalQuoteSerializer):
    recipient = serializers.CharField(max_length=20)


class WithdrawalSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    status_label = serializers.CharField(source="get_status_display")
    fee = serializers.SerializerMethodField()
    queue_position = serializers.SerializerMethodField()
    recipient = serializers.SerializerMethodField()

    class Meta:
        model = Withdrawal
        fields = [
            "id",
            "reference",
            "amount",
            "fee",
            "method",
            "recipient",
            "status",
            "status_label",
            "queue_position",
            "failure_reason",
            "created_at",
            "completed_at",
        ]

    def get_fee(self, obj) -> str:
        return str(obj.actual_fee if obj.actual_fee is not None else obj.estimated_fee)

    def get_queue_position(self, obj) -> int | None:
        return services.queue_position(obj)

    def get_recipient(self, obj) -> str:
        return f"{obj.recipient[:5]}••••{obj.recipient[-2:]}"


class DepositCreateView(APIView):
    @extend_schema(request=DepositCreateSerializer, responses={201: DepositSerializer})
    @idempotent
    def post(self, request):
        serializer = DepositCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deposit = services.create_deposit(
            request.user,
            serializer.validated_data["amount"],
            serializer.validated_data["method"],
            request=request,
        )
        return Response(DepositSerializer(deposit).data, status=status.HTTP_201_CREATED)


class DepositDetailView(APIView):
    @extend_schema(responses=DepositSerializer)
    def get(self, request, public_id):
        deposit = get_object_or_404(Deposit, public_id=public_id, user=request.user)
        deposit = services.refresh_deposit(deposit)
        return Response(DepositSerializer(deposit).data)


class WithdrawalQuoteView(APIView):
    @extend_schema(request=WithdrawalQuoteSerializer, responses={200: dict})
    def post(self, request):
        serializer = WithdrawalQuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quote = services.quote_withdrawal(**serializer.validated_data)
        return Response({k: str(v) for k, v in quote.items()})


class WithdrawalListCreateView(generics.ListAPIView):
    serializer_class = WithdrawalSerializer
    pagination_class = DefaultCursorPagination
    throttle_classes = [ScopedThrottle]
    throttle_scope = "withdrawal"

    def get_queryset(self):
        return Withdrawal.objects.filter(user=self.request.user, purpose="player")

    def get_throttles(self):
        # La limite « 3 retraits par heure » ne s'applique qu'à la création.
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(request=WithdrawalCreateSerializer, responses={201: WithdrawalSerializer})
    @idempotent
    def post(self, request):
        serializer = WithdrawalCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        withdrawal = services.request_withdrawal(request.user, **serializer.validated_data)
        return Response(WithdrawalSerializer(withdrawal).data, status=status.HTTP_201_CREATED)


class WithdrawalDetailView(generics.RetrieveAPIView):
    serializer_class = WithdrawalSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        return Withdrawal.objects.filter(user=self.request.user, purpose="player")


@method_decorator(csrf_exempt, name="dispatch")
class PlopPlopWebhookView(APIView):
    """Notifications PlopPlop : signature HMAC vérifiée, corps brut conservé, réponse immédiate."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(exclude=True)
    def post(self, request):
        event = services.receive_webhook(
            request.body, request.headers.get("X-Webhook-Signature", "")
        )
        if not event.signature_valid:
            return Response({"detail": "invalid signature"}, status=401)
        return Response({"detail": "ok"})
