from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.markdown import render_markdown
from apps.core.models import Department
from apps.core.uploads import validate_document
from apps.fund import services
from apps.fund.models import (
    Application,
    DocumentKind,
    FundCall,
    ProjectFollowUp,
    Sector,
    Story,
)

MAX_FILE_SIZE = 10 * 1024 * 1024


class FundCallSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    departments = serializers.SlugRelatedField(many=True, read_only=True, slug_field="code")
    is_open = serializers.BooleanField(read_only=True)
    description_html = serializers.SerializerMethodField()
    criteria = serializers.SerializerMethodField()
    conditions = serializers.SerializerMethodField()

    class Meta:
        model = FundCall
        fields = [
            "id",
            "title",
            "description",
            "description_html",
            "departments",
            "opens_at",
            "closes_at",
            "is_open",
            "envelope",
            "max_amount_per_project",
            "sectors",
            "required_documents",
            "criteria",
            "conditions",
        ]

    def get_description_html(self, obj) -> str:
        return render_markdown(obj.description)

    def get_criteria(self, obj) -> list[dict]:
        return [
            {"label": c.label, "weight": str(c.weight), "max_points": c.max_points}
            for c in obj.grid.criteria.all()
        ]

    def get_conditions(self, obj) -> list[str]:
        return [str(rule.get_kind_display()) for rule in obj.rules.filter(is_active=True)]


class ApplicationSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    call = serializers.SlugRelatedField(
        slug_field="public_id", queryset=FundCall.objects.filter(is_published=True)
    )
    department = serializers.SlugRelatedField(
        slug_field="code", required=False, queryset=Department.objects.filter(is_active=True)
    )
    sector = serializers.ChoiceField(choices=Sector.choices)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    documents = serializers.SerializerMethodField()
    disbursements = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            "id",
            "call",
            "department",
            "project_name",
            "sector",
            "description",
            "budget_total",
            "amount_requested",
            "use_of_funds",
            "jobs_expected",
            "status",
            "status_label",
            "eligibility_report",
            "amount_granted",
            "documents",
            "disbursements",
            "submitted_at",
            "decided_at",
            "created_at",
        ]
        read_only_fields = [
            "status",
            "eligibility_report",
            "amount_granted",
            "submitted_at",
            "decided_at",
            "created_at",
        ]

    def get_documents(self, obj) -> list[dict]:
        return [{"kind": d.kind, "uploaded_at": d.uploaded_at} for d in obj.documents.all()]

    def get_disbursements(self, obj) -> list[dict]:
        return [
            {
                "tranche": d.tranche,
                "amount": str(d.amount),
                "status": d.status,
                "status_label": d.get_status_display(),
                "paid_at": d.paid_at,
            }
            for d in obj.disbursements.all()
        ]


class StorySerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    body_html = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()

    class Meta:
        model = Story
        fields = ["id", "title", "body", "body_html", "photo", "department", "published_at"]

    def get_body_html(self, obj) -> str:
        return render_markdown(obj.body)

    def get_department(self, obj) -> str | None:
        return obj.application.department.code if obj.application_id else None


class FundCallListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = FundCallSerializer
    pagination_class = None

    def get_queryset(self):
        return FundCall.objects.filter(is_published=True).prefetch_related("departments")


class FundCallDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = FundCallSerializer
    lookup_field = "public_id"
    queryset = FundCall.objects.filter(is_published=True)


class ApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = ApplicationSerializer
    pagination_class = None

    def get_queryset(self):
        return Application.objects.filter(applicant=self.request.user).select_related("call")

    def perform_create(self, serializer):
        data = dict(serializer.validated_data)
        call = data.pop("call")
        serializer.instance = services.start_application(call, self.request.user, **data)


class ApplicationDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = ApplicationSerializer
    lookup_field = "public_id"
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        return Application.objects.filter(applicant=self.request.user)

    def perform_update(self, serializer):
        data = dict(serializer.validated_data)
        data.pop("call", None)
        serializer.instance = services.update_application(serializer.instance, **data)


def _own_application(request, public_id):
    return get_object_or_404(Application, public_id=public_id, applicant=request.user)


class ApplicationDocumentView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    class DocumentInput(serializers.Serializer):
        kind = serializers.ChoiceField(choices=DocumentKind.choices)
        file = serializers.FileField()

        def validate_file(self, value):
            if value.size > MAX_FILE_SIZE:
                raise serializers.ValidationError("10 Mo maximum.")
            validate_document(value)
            return value

    @extend_schema(request=DocumentInput, responses={201: dict})
    def post(self, request, public_id):
        application = _own_application(request, public_id)
        data = self.DocumentInput(data=request.data)
        data.is_valid(raise_exception=True)
        document = services.add_document(
            application, data.validated_data["kind"], data.validated_data["file"]
        )
        return Response(
            {"kind": document.kind, "uploaded_at": document.uploaded_at},
            status=status.HTTP_201_CREATED,
        )


class ApplicationSubmitView(APIView):
    @extend_schema(request=None, responses=ApplicationSerializer)
    def post(self, request, public_id):
        application = services.submit(_own_application(request, public_id))
        return Response(ApplicationSerializer(application).data)


class FollowUpReportView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    class ReportInput(serializers.Serializer):
        text = serializers.CharField(max_length=5000)
        jobs_created = serializers.IntegerField(min_value=0, required=False)
        revenue = serializers.DecimalField(
            max_digits=14, decimal_places=2, min_value=0, required=False
        )
        photos = serializers.ListField(child=serializers.ImageField(), required=False, max_length=5)

    @extend_schema(request=ReportInput, responses={201: dict})
    def post(self, request, public_id):
        application = _own_application(request, public_id)
        data = self.ReportInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        follow_up = services.add_follow_up(
            application,
            request.user,
            kind=ProjectFollowUp.Kind.REPORT,
            text=values["text"],
            jobs_created=values.get("jobs_created"),
            revenue=values.get("revenue"),
            photos=values.get("photos", []),
        )
        return Response(
            {"id": follow_up.pk, "created_at": follow_up.created_at}, status=status.HTTP_201_CREATED
        )


class StoryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = StorySerializer
    pagination_class = None

    def get_queryset(self):
        return Story.objects.filter(is_published=True).select_related("application__department")
