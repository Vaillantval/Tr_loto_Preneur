from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts import services
from apps.accounts.models import OTPChallenge, User
from apps.core.api.throttling import ScopedThrottle
from apps.core.api.utils import client_ip
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings

from . import serializers as s

GENERIC_OTP_RESPONSE = {"detail": "sent"}


def _device(user, data, request):
    services.register_device(
        user,
        data.get("device_id", ""),
        platform=data.get("platform", ""),
        app_version=data.get("app_version", ""),
        ip_address=client_ip(request),
    )


def _session(user, request):
    return {
        "user": s.MeSerializer(user, context={"request": request}).data,
        "tokens": services.tokens_for(user),
    }


class AuthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedThrottle]
    throttle_scope = "auth"


class RegisterView(AuthView):
    @extend_schema(request=s.RegisterSerializer, responses={201: dict})
    def post(self, request):
        serializer = s.RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        device = {k: data.pop(k, "") for k in ("device_id", "platform", "app_version")}
        user = services.register(**data, ip_address=client_ip(request))
        if not user.is_active:  # OTP exigé : le compte s'active après vérification
            services.send_otp(
                user.phone_number,
                OTPChallenge.Purpose.REGISTER,
                user=user,
                language=user.preferred_language,
            )
            return Response(
                {"user": s.MeSerializer(user).data, "otp_required": True},
                status=status.HTTP_201_CREATED,
            )
        _device(user, device, request)
        return Response(
            {**_session(user, request), "otp_required": False}, status=status.HTTP_201_CREATED
        )


class OTPSendView(AuthView):
    throttle_scope = "otp"

    @extend_schema(request=s.OTPSendSerializer, responses={200: dict})
    def post(self, request):
        serializer = s.OTPSendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone_number"]
        purpose = serializer.validated_data["purpose"]
        if purpose == OTPChallenge.Purpose.PASSWORD_RESET:
            services.request_password_reset(phone, request.LANGUAGE_CODE)
        else:
            user = User.objects.filter(
                phone_number=phone, is_active=False, phone_verified_at__isnull=True
            ).first()
            if user and PlatformSettings.load().otp_required:
                services.send_otp(phone, purpose, user=user, language=user.preferred_language)
        # Réponse identique que le compte existe ou non (pas d'énumération des numéros).
        return Response(GENERIC_OTP_RESPONSE)


class OTPVerifyView(AuthView):
    throttle_scope = "otp"

    @extend_schema(request=s.OTPVerifySerializer, responses={200: dict})
    def post(self, request):
        serializer = s.OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.complete_registration(data["phone_number"], data["code"])
        _device(user, data, request)
        return Response(_session(user, request))


class LoginView(AuthView):
    @extend_schema(request=s.LoginSerializer, responses={200: dict})
    def post(self, request):
        serializer = s.LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.login(data["phone_number"], data["password"], ip_address=client_ip(request))
        _device(user, data, request)
        return Response(_session(user, request))


class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedThrottle]
    throttle_scope = "auth"


class LogoutView(APIView):
    @extend_schema(request=s.LogoutSerializer, responses={205: None})
    def post(self, request):
        serializer = s.LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("uid")) != str(request.user.public_id):
                raise BusinessError("invalid_token", _("Jeton invalide."))
            token.blacklist()
        except TokenError as exc:
            raise BusinessError("invalid_token", _("Jeton invalide.")) from exc
        return Response(status=status.HTTP_205_RESET_CONTENT)


class PasswordResetView(AuthView):
    throttle_scope = "otp"

    @extend_schema(request=s.PasswordResetSerializer, responses={200: dict})
    def post(self, request):
        serializer = s.PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(
            serializer.validated_data["phone_number"], request.LANGUAGE_CODE
        )
        return Response(GENERIC_OTP_RESPONSE)


class PasswordResetConfirmView(AuthView):
    throttle_scope = "otp"

    @extend_schema(request=s.PasswordResetConfirmSerializer, responses={200: dict})
    def post(self, request):
        serializer = s.PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.confirm_password_reset(data["phone_number"], data["code"], data["new_password"])
        return Response({"detail": "password_changed"})


class MeView(APIView):
    @extend_schema(responses=s.MeSerializer)
    def get(self, request):
        return Response(s.MeSerializer(request.user).data)

    @extend_schema(request=s.MeSerializer, responses=s.MeSerializer)
    def patch(self, request):
        serializer = s.MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AcceptTermsView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request):
        versions = services.accept_current_terms(request.user, client_ip(request))
        return Response(
            {
                "accepted": [f"{v.page.slug}@{v.number}" for v in versions],
                "terms_up_to_date": services.terms_up_to_date(request.user),
            }
        )


class SelfExclusionView(APIView):
    @extend_schema(request=s.SelfExclusionSerializer, responses={200: dict})
    def post(self, request):
        serializer = s.SelfExclusionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        until = services.set_self_exclusion(request.user, serializer.validated_data["days"])
        return Response({"self_excluded_until": until})
