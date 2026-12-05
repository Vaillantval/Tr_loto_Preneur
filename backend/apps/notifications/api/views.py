from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications import services
from apps.notifications.events import IN_APP
from apps.notifications.models import Notification, NotificationPreference


class PushTokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=255)
    platform = serializers.ChoiceField(choices=["android", "ios"], default="android")


class PushTokenView(APIView):
    """L'app envoie l'identifiant Firebase de l'appareil (FID) après chaque connexion."""

    @extend_schema(request=PushTokenSerializer, responses={201: PushTokenSerializer})
    def post(self, request):
        data = PushTokenSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.register_push_token(request.user, **data.validated_data)
        return Response(data.validated_data, status=status.HTTP_201_CREATED)

    @extend_schema(request=PushTokenSerializer, responses={204: None})
    def delete(self, request):
        token = str(request.data.get("token", ""))
        services.unregister_push_token(request.user, token)
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "event", "title", "body", "data", "is_read", "read_at", "created_at"]

    def get_is_read(self, obj) -> bool:
        return obj.read_at is not None


class NotificationListView(generics.ListAPIView):
    """Notifications dans l'application (les plus récentes d'abord)."""

    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user, channel=IN_APP)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["unread"] = self.get_queryset().filter(read_at__isnull=True).count()
        return response


class NotificationReadView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        services.mark_read(request.user, [pk])
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationReadAllView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        services.mark_read(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["push", "email", "sms"]


class PreferenceView(generics.RetrieveUpdateAPIView):
    """Canaux acceptés pour les notifications non critiques (gains, annulations et
    retraits échoués sont toujours envoyés)."""

    serializer_class = PreferenceSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return services.preferences(self.request.user)
