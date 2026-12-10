from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.uploads import validate_document, validate_image
from apps.kyc import services
from apps.kyc.models import KYCDocument, KYCProfile

MAX_FILE_SIZE = 8 * 1024 * 1024


class KYCStatusSerializer(serializers.ModelSerializer):
    documents = serializers.SerializerMethodField()
    last_rejection_reason = serializers.SerializerMethodField()

    class Meta:
        model = KYCProfile
        fields = [
            "level",
            "requested_level",
            "status",
            "id_type",
            "submitted_at",
            "documents",
            "last_rejection_reason",
        ]

    def get_documents(self, obj) -> list[str]:
        return sorted({d.kind for d in obj.documents.all()})

    def get_last_rejection_reason(self, obj) -> str | None:
        last = obj.reviews.first()
        return last.reason if last and last.decision == "rejected" else None


class KYCSubmitSerializer(serializers.Serializer):
    level = serializers.ChoiceField(choices=[1, 2])
    id_type = serializers.ChoiceField(choices=["cin", "nif", "passport"])
    id_number = serializers.CharField(min_length=4, max_length=30)
    id_front = serializers.FileField(required=False, validators=[validate_document])
    id_back = serializers.FileField(required=False, validators=[validate_document])
    selfie = serializers.FileField(required=False, validators=[validate_image])

    def validate(self, attrs):
        for kind in KYCDocument.Kind.values:
            file = attrs.get(kind)
            if file and file.size > MAX_FILE_SIZE:
                raise serializers.ValidationError({kind: _("Fichier trop volumineux (8 Mo max).")})
        return attrs


class KYCView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(responses=KYCStatusSerializer)
    def get(self, request):
        profile = services.get_profile(request.user)
        return Response(KYCStatusSerializer(profile).data)

    @extend_schema(request=KYCSubmitSerializer, responses=KYCStatusSerializer)
    def post(self, request):
        serializer = KYCSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        documents = {kind: data[kind] for kind in KYCDocument.Kind.values if data.get(kind)}
        profile = services.submit(
            request.user,
            level=data["level"],
            id_type=data["id_type"],
            id_number=data["id_number"],
            documents=documents,
        )
        return Response(KYCStatusSerializer(profile).data, status=201)
