import pytest
import responses
from django.contrib import admin
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import RequestFactory, override_settings
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.sms import (
    ConsoleSmsProvider,
    SmsProviderError,
    TwilioVerifyProvider,
    get_sms_provider,
)
from apps.audit.models import AuditLog

pytestmark = pytest.mark.django_db

TWILIO = {
    "TWILIO_ACCOUNT_SID": "AC123",
    "TWILIO_AUTH_TOKEN": "tok",
    "TWILIO_VERIFY_SERVICE_SID": "VA456",
    "SMS_PROVIDER": "twilio",
    "IS_DEMO_ENVIRONMENT": False,
}
BASE = "https://verify.twilio.com/v2/Services/VA456"


def test_demo_always_uses_console():
    with override_settings(**{**TWILIO, "IS_DEMO_ENVIRONMENT": True}):
        assert isinstance(get_sms_provider(), ConsoleSmsProvider)
    with override_settings(**TWILIO):
        assert isinstance(get_sms_provider(), TwilioVerifyProvider)
    with override_settings(**{**TWILIO, "SMS_PROVIDER": "autre"}), pytest.raises(SmsProviderError):
        get_sms_provider()
    with override_settings(**{**TWILIO, "TWILIO_AUTH_TOKEN": ""}), pytest.raises(SmsProviderError):
        get_sms_provider()


@responses.activate
@override_settings(**TWILIO)
def test_twilio_send_and_check():
    responses.post(f"{BASE}/Verifications", json={"sid": "VE1", "status": "pending"})
    responses.post(f"{BASE}/VerificationCheck", json={"status": "approved"})
    provider = TwilioVerifyProvider()
    assert provider.send("50937000000", "register", "ht") == "VE1"
    sent = responses.calls[0].request
    assert "To=%2B50937000000" in sent.body and "Locale=fr" in sent.body
    assert provider.check("50937000000", "123456") is True


@responses.activate
@override_settings(**TWILIO)
def test_twilio_errors():
    responses.post(f"{BASE}/VerificationCheck", status=404)
    assert TwilioVerifyProvider().check("50937000000", "1") is False
    responses.replace(responses.POST, f"{BASE}/VerificationCheck", status=500)
    with pytest.raises(SmsProviderError):
        TwilioVerifyProvider().check("50937000000", "1")
    responses.post(f"{BASE}/Verifications", status=400, json={})
    with pytest.raises(SmsProviderError):
        TwilioVerifyProvider().send("50937000000", "register")


@responses.activate
@override_settings(**TWILIO)
def test_sms_outage_returns_503(api_client, player):
    responses.post(f"{BASE}/Verifications", status=503)
    response = api_client.post(
        "/api/v1/auth/password/reset/", {"phone_number": player.phone_number}, format="json"
    )
    assert response.status_code == 503
    assert response.json()["code"] == "sms_unavailable"


def test_admin_requires_verified_totp_when_enabled(superuser):
    request = RequestFactory().get("/gestion/")
    request.user = superuser
    superuser.is_verified = lambda: False
    with override_settings(ADMIN_REQUIRE_OTP=True):
        assert admin.site.has_permission(request) is False
        superuser.is_verified = lambda: True
        assert admin.site.has_permission(request) is True
    superuser.is_verified = lambda: False
    with override_settings(ADMIN_REQUIRE_OTP=False):
        assert admin.site.has_permission(request) is True


def test_admin_login_uses_otp_form_when_enabled(client):
    with override_settings(ADMIN_REQUIRE_OTP=True):
        response = client.get("/gestion/login/")
        assert "otp/admin111/login.html" in [t.name for t in response.templates]
        assert "otp_token" in str(response.context["form"].fields)
    with override_settings(ADMIN_REQUIRE_OTP=False):
        response = client.get("/gestion/login/")
        assert "otp_token" not in str(response.context["form"].fields)


def test_setup_totp_command(superuser, player, capsys):
    call_command("setup_totp", superuser.phone_number)
    assert TOTPDevice.objects.filter(user=superuser, confirmed=True).count() == 1
    assert "otpauth://totp/" in capsys.readouterr().out
    with pytest.raises(CommandError):
        call_command("setup_totp", superuser.phone_number)
    call_command("setup_totp", superuser.phone_number, "--replace")
    assert TOTPDevice.objects.filter(user=superuser).count() == 1
    with pytest.raises(CommandError):
        call_command("setup_totp", player.phone_number)  # pas membre du staff


def test_admin_user_change_never_logs_password(client, superuser, player):
    client.force_login(superuser)
    url = reverse("admin:accounts_user_change", args=[player.pk])
    form = client.get(url).context["adminform"].form
    data = {k: v for k, v in form.initial.items() if v is not None}
    data.update(
        {
            "first_name": "Jeanne",
            "groups": [g.pk for g in player.groups.all()],
            "user_permissions": [],
            "department": player.department_id,
            "date_joined_0": player.date_joined.strftime("%Y-%m-%d"),
            "date_joined_1": player.date_joined.strftime("%H:%M:%S"),
        }
    )
    for key in ("last_login", "phone_verified_at", "locked_until", "self_excluded_until"):
        data.pop(key, None)
    data.update(
        {
            f"devices-{k}": v
            for k, v in {"TOTAL_FORMS": 0, "INITIAL_FORMS": 0, "MAX_NUM_FORMS": 1000}.items()
        }
    )
    response = client.post(url, data)
    assert response.status_code == 302, response.context["adminform"].form.errors
    entry = AuditLog.objects.get(action="user.updated")
    assert entry.after == {"first_name": "Jeanne"}
    assert "password" not in (entry.before or {})


def test_admin_unlock_action(client, superuser, player):
    from django.utils import timezone

    player.locked_until = timezone.now() + timezone.timedelta(minutes=10)
    player.save()
    client.force_login(superuser)
    client.post(
        reverse("admin:accounts_user_changelist"),
        {"action": "unlock_accounts", "_selected_action": [player.pk]},
    )
    player.refresh_from_db()
    assert player.locked_until is None
    assert AuditLog.objects.filter(action="account.unlocked").exists()


def test_has_role(superuser, player):
    assert player.has_role("player") and not player.has_role("admin")
    assert superuser.has_role("superadmin")
