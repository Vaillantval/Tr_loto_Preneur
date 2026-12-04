from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.pagination import DefaultCursorPagination
from apps.wallet.models import LedgerLine
from apps.wallet.services import balances, get_or_create_wallet


class WalletSerializer(serializers.Serializer):
    currency = serializers.CharField()
    total = serializers.DecimalField(max_digits=14, decimal_places=2)
    available = serializers.DecimalField(max_digits=14, decimal_places=2)
    winnings = serializers.DecimalField(max_digits=14, decimal_places=2)
    locked = serializers.DecimalField(max_digits=14, decimal_places=2)
    withdrawable = serializers.DecimalField(max_digits=14, decimal_places=2)


class TransactionSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="entry.public_id")
    reference = serializers.CharField(source="entry.reference")
    kind = serializers.CharField(source="entry.kind")
    kind_label = serializers.CharField(source="entry.get_kind_display")
    description = serializers.CharField(source="entry.description")
    bucket = serializers.SerializerMethodField()
    amount = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(source="entry.created_at")

    class Meta:
        model = LedgerLine
        fields = [
            "id",
            "reference",
            "kind",
            "kind_label",
            "description",
            "bucket",
            "amount",
            "created_at",
        ]

    def get_bucket(self, obj) -> str:
        return obj.account.code.rsplit(":", 1)[-1]

    def get_amount(self, obj) -> str:
        # Comptes joueur = passif : un crédit augmente le solde.
        return str(obj.credit - obj.debit)


class WalletView(APIView):
    @extend_schema(responses=WalletSerializer)
    def get(self, request):
        b = balances(request.user)
        return Response(
            WalletSerializer(
                {
                    "currency": "HTG",
                    "total": b.total,
                    "available": b.available,
                    "winnings": b.winnings,
                    "locked": b.locked,
                    "withdrawable": b.withdrawable,
                }
            ).data
        )


class TransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer
    pagination_class = DefaultCursorPagination

    def get_queryset(self):
        wallet = get_or_create_wallet(self.request.user)
        return LedgerLine.objects.filter(account_id__in=wallet.account_ids).select_related(
            "entry", "account"
        )
