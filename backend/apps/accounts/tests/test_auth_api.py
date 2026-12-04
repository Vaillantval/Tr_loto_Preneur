from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Device, OTPChallenge, User
from apps.audit.models import AuditLog
from apps.core.models import Page, PlatformSettings

pytestmark = pytest.mark.django_db

PHONE = "50937112233"


def payload(**overrides):
    data = {
        "phone_number": "+509 3711 2233",
        "password": "Bon-mot-2026",
        "first_name": "Marie",
        "last_name": "Joseph",
        "date_of_birth": "1995-03-12",
        "department": "NRD",
        "preferred_language": "ht",
        "accept_terms": True,
        "device_id": "android-abc",
        "platform": "android",
    }
    data.update(overrides)
    return data


def enable_otp():
    platform = PlatformSettings.load()
    platform.otp_required = True
    platform.save()


def publish_terms():
    for slug in ("conditions-generales", "reglement-du-jeu"):
        page = Page.objects.get(slug=slug)
        page.body_fr = "Texte"
        page.save()
        page.publish_new_version()


def test_register_without_otp_returns_tokens(api_client):
    publish_terms()
    response = api_client.post("/api/v1/auth/register/", payload(), format="json")
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["otp_required"] is False
    assert {"access", "refresh"} <= set(data["tokens"])
    assert data["user"]["phone_number"] == PHONE
    assert data["user"]["roles"] == ["player"]
    assert data["user"]["terms_up_to_date"] is True
    user = User.objects.get(phone_number=PHONE)
    assert user.is_active and hasattr(user, "wallet")
    assert user.terms_acceptances.count() == 2
    assert Device.objects.filter(user=user, device_id="android-abc").exists()
    assert AuditLog.objects.filter(action="account.registered").exists()


def test_register_requires_terms_when_published(api_client):
    publish_terms()
    response = api_client.post("/api/v1/auth/register/", payload(accept_terms=False), format="json")
    assert response.status_code == 400
    assert response.json()["code"] == "terms_required"


def test_register_rejects_minor_duplicate_and_bad_phone(api_client):
    minor = (date.today() - timedelta(days=17 * 365)).isoformat()
    response = api_client.post(
        "/api/v1/auth/register/", payload(date_of_birth=minor), format="json"
    )
    assert response.status_code == 400
    assert "date_of_birth" in response.json()["details"]
    assert api_client.post("/api/v1/auth/register/", payload(), format="json").status_code == 201
    dup = api_client.post("/api/v1/auth/register/", payload(), format="json")
    assert dup.json()["code"] == "phone_taken"
    bad = api_client.post("/api/v1/auth/register/", payload(phone_number="12345"), format="json")
    assert "phone_number" in bad.json()["details"]


def test_register_with_otp_flow(api_client):
    enable_otp()
    response = api_client.post("/api/v1/auth/register/", payload(), format="json")
    assert response.status_code == 201
    assert response.json()["otp_required"] is True
    assert "tokens" not in response.json()
    user = User.objects.get(phone_number=PHONE)
    assert not user.is_active
    assert (
        OTPChallenge.objects.filter(
            phone_number=PHONE, purpose="register", status="pending"
        ).count()
        == 1
    )

    login = api_client.post(
        "/api/v1/auth/login/", {"phone_number": PHONE, "password": "Bon-mot-2026"}, format="json"
    )
    assert login.status_code == 403 and login.json()["code"] == "phone_not_verified"

    wrong = api_client.post(
        "/api/v1/auth/otp/verify/", {"phone_number": PHONE, "code": "123456"}, format="json"
    )
    assert wrong.json()["code"] == "otp_invalid"

    resend = api_client.post(
        "/api/v1/auth/otp/send/", {"phone_number": PHONE, "purpose": "register"}, format="json"
    )
    assert resend.json() == {"detail": "sent"}
    assert OTPChallenge.objects.filter(phone_number=PHONE, status="pending").count() == 1

    ok = api_client.post(
        "/api/v1/auth/otp/verify/", {"phone_number": PHONE, "code": "000000"}, format="json"
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["phone_verified"] is True
    user.refresh_from_db()
    assert user.is_active and user.phone_verified_at


def test_otp_max_attempts_and_expiry(api_client):
    enable_otp()
    api_client.post("/api/v1/auth/register/", payload(), format="json")
    for _ in range(5):
        api_client.post(
            "/api/v1/auth/otp/verify/", {"phone_number": PHONE, "code": "999999"}, format="json"
        )
    blocked = api_client.post(
        "/api/v1/auth/otp/verify/", {"phone_number": PHONE, "code": "000000"}, format="json"
    )
    assert blocked.json()["code"] == "otp_expired"

    api_client.post(
        "/api/v1/auth/otp/send/", {"phone_number": PHONE, "purpose": "register"}, format="json"
    )
    OTPChallenge.objects.filter(status="pending").update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    expired = api_client.post(
        "/api/v1/auth/otp/verify/", {"phone_number": PHONE, "code": "000000"}, format="json"
    )
    assert expired.json()["code"] == "otp_expired"


def test_otp_send_does_not_reveal_unknown_numbers(api_client):
    enable_otp()
    response = api_client.post(
        "/api/v1/auth/otp/send/",
        {"phone_number": "50930000000", "purpose": "register"},
        format="json",
    )
    assert response.json() == {"detail": "sent"}
    assert not OTPChallenge.objects.exists()


def test_login_lockout_and_unlock(api_client, player):
    creds = {"phone_number": player.phone_number, "password": "wrong"}
    for _ in range(5):
        assert api_client.post("/api/v1/auth/login/", creds, format="json").status_code == 401
    good = {"phone_number": player.phone_number, "password": "Secret-pass-2026"}
    locked = api_client.post("/api/v1/auth/login/", good, format="json")
    assert locked.status_code == 423 and locked.json()["code"] == "account_locked"
    assert AuditLog.objects.filter(action="account.locked").exists()
    User.objects.filter(pk=player.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
    assert api_client.post("/api/v1/auth/login/", good, format="json").status_code == 200
    player.refresh_from_db()
    assert player.failed_login_attempts == 0 and player.locked_until is None


def test_login_unknown_phone_is_generic(api_client):
    for phone in ("50930000000", "abc"):
        response = api_client.post(
            "/api/v1/auth/login/", {"phone_number": phone, "password": "x"}, format="json"
        )
        assert response.status_code == 401
        assert response.json()["code"] == "invalid_credentials"


def test_refresh_rotation_and_logout(api_client, player):
    session = api_client.post(
        "/api/v1/auth/login/",
        {"phone_number": player.phone_number, "password": "Secret-pass-2026", "device_id": "dev-1"},
        format="json",
    ).json()
    refreshed = api_client.post(
        "/api/v1/auth/refresh/", {"refresh": session["tokens"]["refresh"]}, format="json"
    )
    assert refreshed.status_code == 200
    new = refreshed.json()
    # L'ancien refresh est blacklisté après rotation
    assert (
        api_client.post(
            "/api/v1/auth/refresh/", {"refresh": session["tokens"]["refresh"]}, format="json"
        ).status_code
        == 401
    )

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new['access']}")
    assert api_client.get("/api/v1/me/").status_code == 200
    logout = api_client.post("/api/v1/auth/logout/", {"refresh": new["refresh"]}, format="json")
    assert logout.status_code == 205
    assert (
        api_client.post(
            "/api/v1/auth/refresh/", {"refresh": new["refresh"]}, format="json"
        ).status_code
        == 401
    )
    bad = api_client.post("/api/v1/auth/logout/", {"refresh": "garbage"}, format="json")
    assert bad.json()["code"] == "invalid_token"


def test_password_reset_flow(api_client, player):
    session = api_client.post(
        "/api/v1/auth/login/",
        {"phone_number": player.phone_number, "password": "Secret-pass-2026"},
        format="json",
    ).json()
    assert api_client.post(
        "/api/v1/auth/password/reset/", {"phone_number": player.phone_number}, format="json"
    ).json() == {"detail": "sent"}
    assert OTPChallenge.objects.filter(purpose="password_reset").count() == 1
    confirm = api_client.post(
        "/api/v1/auth/password/reset/confirm/",
        {"phone_number": player.phone_number, "code": "000000", "new_password": "Nouveau-2027"},
        format="json",
    )
    assert confirm.status_code == 200
    assert (
        api_client.post(
            "/api/v1/auth/login/",
            {"phone_number": player.phone_number, "password": "Nouveau-2027"},
            format="json",
        ).status_code
        == 200
    )
    # Toutes les sessions précédentes sont révoquées
    assert (
        api_client.post(
            "/api/v1/auth/refresh/", {"refresh": session["tokens"]["refresh"]}, format="json"
        ).status_code
        == 401
    )


def test_password_reset_unknown_phone_is_silent(api_client):
    response = api_client.post(
        "/api/v1/auth/password/reset/", {"phone_number": "50930000000"}, format="json"
    )
    assert response.json() == {"detail": "sent"}
    assert not OTPChallenge.objects.exists()


def test_me_get_and_patch(auth_client, player):
    data = auth_client.get("/api/v1/me/").json()
    assert data["id"] == str(player.public_id)
    assert data["department"] == "OUE" and data["kyc_level"] == 0
    patched = auth_client.patch(
        "/api/v1/me/",
        {"preferred_language": "en", "department": "SUD", "phone_number": "50939999999"},
        format="json",
    )
    assert patched.status_code == 200
    player.refresh_from_db()
    assert (player.preferred_language, player.department.code) == ("en", "SUD")
    assert player.phone_number != "50939999999"
    bad = auth_client.patch("/api/v1/me/", {"preferred_language": "es"}, format="json")
    assert bad.status_code == 400


def test_accept_terms_after_new_version(auth_client, player):
    publish_terms()
    assert auth_client.get("/api/v1/me/").json()["terms_up_to_date"] is False
    response = auth_client.post("/api/v1/me/terms/accept/").json()
    assert response["terms_up_to_date"] is True
    assert sorted(response["accepted"]) == ["conditions-generales@1", "reglement-du-jeu@1"]
    Page.objects.get(slug="reglement-du-jeu").publish_new_version()
    assert auth_client.get("/api/v1/me/").json()["terms_up_to_date"] is False


def test_self_exclusion_can_only_be_extended(auth_client, player):
    assert (
        auth_client.post("/api/v1/me/self-exclusion/", {"days": 30}, format="json").status_code
        == 200
    )
    player.refresh_from_db()
    assert player.is_self_excluded
    shorter = auth_client.post("/api/v1/me/self-exclusion/", {"days": 7}, format="json")
    assert shorter.json()["code"] == "exclusion_cannot_shorten"
    assert (
        auth_client.post("/api/v1/me/self-exclusion/", {"days": 3}, format="json").status_code
        == 400
    )


def test_errors_are_translated(api_client):
    response = api_client.post(
        "/api/v1/auth/login/",
        {"phone_number": "50930000000", "password": "x"},
        format="json",
        HTTP_ACCEPT_LANGUAGE="ht",
    )
    assert response.json()["message"] == "Nimewo oswa modpas la pa bon."


def test_expire_otp_task(api_client):
    from apps.accounts.tasks import expire_otp_challenges

    enable_otp()
    api_client.post("/api/v1/auth/register/", payload(), format="json")
    assert expire_otp_challenges() == 0
    OTPChallenge.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert expire_otp_challenges() == 1
    assert OTPChallenge.objects.get().status == "expired"
