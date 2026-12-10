from django.conf import settings
from django.contrib.auth import password_validation
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from apps.accounts.models import OTPChallenge, User
from apps.accounts.phone import normalize_phone
from apps.accounts.services import SELF_EXCLUSION_DAYS, terms_up_to_date
from apps.core.models import Department

LANGUAGE_CHOICES = [code for code, _name in settings.LANGUAGES]


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        try:
            return normalize_phone(value)
        except Exception as exc:
            raise serializers.ValidationError(
                _("Numéro de téléphone haïtien invalide (format 509XXXXXXXX).")
            ) from exc


class DepartmentField(serializers.SlugRelatedField):
    def __init__(self, **kwargs):
        super().__init__(
            slug_field="code", queryset=Department.objects.filter(is_active=True), **kwargs
        )


class DeviceMixin(serializers.Serializer):
    device_id = serializers.CharField(max_length=128, required=False, allow_blank=True)
    platform = serializers.CharField(max_length=20, required=False, allow_blank=True)
    app_version = serializers.CharField(max_length=20, required=False, allow_blank=True)


class RegisterSerializer(DeviceMixin):
    phone_number = PhoneField()
    password = serializers.CharField(write_only=True, min_length=6, max_length=128)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    date_of_birth = serializers.DateField()
    department = DepartmentField()
    preferred_language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default="fr")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    accept_terms = serializers.BooleanField(default=False)

    def validate_date_of_birth(self, value):
        today = timezone.localdate()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if age < settings.MINIMUM_AGE:
            raise serializers.ValidationError(
                _("Vous devez avoir au moins %(age)s ans.") % {"age": settings.MINIMUM_AGE}
            )
        return value

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value


class OTPSendSerializer(serializers.Serializer):
    phone_number = PhoneField()
    purpose = serializers.ChoiceField(
        choices=[OTPChallenge.Purpose.REGISTER, OTPChallenge.Purpose.PASSWORD_RESET]
    )


class OTPVerifySerializer(DeviceMixin):
    phone_number = PhoneField()
    code = serializers.CharField(max_length=10)


class LoginSerializer(DeviceMixin):
    phone_number = serializers.CharField(max_length=30)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class PasswordResetSerializer(serializers.Serializer):
    phone_number = PhoneField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    phone_number = PhoneField()
    code = serializers.CharField(max_length=10)
    new_password = serializers.CharField(min_length=6, max_length=128, write_only=True)

    def validate_new_password(self, value):
        password_validation.validate_password(value)
        return value


class SelfExclusionSerializer(serializers.Serializer):
    days = serializers.ChoiceField(choices=SELF_EXCLUSION_DAYS)


class MeSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    department = DepartmentField(allow_null=True, required=False)
    phone_verified = serializers.SerializerMethodField()
    terms_up_to_date = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    kyc_level = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "phone_number",
            "first_name",
            "last_name",
            "email",
            "date_of_birth",
            "department",
            "preferred_language",
            "phone_verified",
            "terms_up_to_date",
            "roles",
            "kyc_level",
            "self_excluded_until",
            "date_joined",
        ]
        read_only_fields = ["phone_number", "date_of_birth", "self_excluded_until", "date_joined"]

    def get_phone_verified(self, obj) -> bool:
        return obj.phone_verified_at is not None

    def get_terms_up_to_date(self, obj) -> bool:
        return terms_up_to_date(obj)

    def get_roles(self, obj) -> list[str]:
        return sorted(obj.groups.values_list("name", flat=True))

    def get_kyc_level(self, obj) -> int:
        from apps.kyc.services import current_level

        return current_level(obj)

    def validate_preferred_language(self, value):
        if value not in LANGUAGE_CHOICES:
            raise serializers.ValidationError(_("Langue inconnue."))
        return value
