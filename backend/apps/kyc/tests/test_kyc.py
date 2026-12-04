import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings
from apps.kyc import services
from apps.kyc.models import KYCProfile

pytestmark = pytest.mark.django_db


def image(name="piece.jpg"):
    return SimpleUploadedFile(name, b"\xff\xd8\xff fake jpeg", content_type="image/jpeg")


def submit_level1(client):
    return client.post(
        "/api/v1/me/kyc/",
        {
            "level": 1,
            "id_type": "cin",
            "id_number": "001-234-567-8",
            "id_front": image("recto.jpg"),
            "id_back": image("verso.jpg"),
        },
        format="multipart",
    )


def test_get_status_starts_empty(auth_client):
    data = auth_client.get("/api/v1/me/kyc/").json()
    assert (data["level"], data["status"], data["documents"]) == (0, "none", [])


def test_submit_requires_documents(auth_client):
    response = auth_client.post(
        "/api/v1/me/kyc/",
        {"level": 2, "id_type": "cin", "id_number": "0012345678", "id_front": image()},
        format="multipart",
    )
    assert response.status_code == 400
    assert response.json()["details"]["missing"] == ["id_back", "selfie"]


def test_submit_and_review_cycle(auth_client, player, superuser):
    response = submit_level1(auth_client)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["documents"] == ["id_back", "id_front"]
    profile = KYCProfile.objects.get(user=player)
    assert profile.id_number_last4 == "67-8"
    stored = profile.documents.first().file.name
    assert stored.startswith(f"kyc/{player.public_id}/") and "recto" not in stored
    assert submit_level1(auth_client).json()["code"] == "kyc_pending"

    with pytest.raises(BusinessError):
        services.review(profile, player, "approved")  # pas sa propre demande
    with pytest.raises(BusinessError):
        services.review(profile, superuser, "rejected")  # motif obligatoire
    services.review(profile, superuser, "rejected", "Photo floue")
    data = auth_client.get("/api/v1/me/kyc/").json()
    assert data["status"] == "rejected" and data["last_rejection_reason"] == "Photo floue"

    submit_level1(auth_client)
    services.review(KYCProfile.objects.get(user=player), superuser, "approved")
    assert auth_client.get("/api/v1/me/").json()["kyc_level"] == 1
    assert AuditLog.objects.filter(action="kyc.approved").exists()
    with pytest.raises(BusinessError):
        services.review(KYCProfile.objects.get(user=player), superuser, "approved")


def test_file_size_and_type_limits(auth_client):
    big = SimpleUploadedFile("big.jpg", b"0" * (8 * 1024 * 1024 + 1), content_type="image/jpeg")
    response = auth_client.post(
        "/api/v1/me/kyc/",
        {
            "level": 1,
            "id_type": "cin",
            "id_number": "12345678",
            "id_front": big,
            "id_back": image(),
        },
        format="multipart",
    )
    assert response.status_code == 400
    with pytest.raises(BusinessError):
        services.submit(
            KYCProfile.objects.none().model(),
            level=3,
            id_type="cin",
            id_number="1234",
            documents={},
        )


def test_can_withdraw_follows_platform_setting(player, superuser):
    assert services.can_withdraw(player)
    platform = PlatformSettings.load()
    platform.kyc_level_required_for_withdrawal = 1
    platform.save()
    assert not services.can_withdraw(player)
    profile = services.submit(
        player,
        level=1,
        id_type="nif",
        id_number="123-456-789",
        documents={"id_front": image(), "id_back": image()},
    )
    services.review(profile, superuser, "approved")
    assert services.can_withdraw(player)


def test_admin_review_actions(client, superuser, player):
    services.submit(
        player,
        level=1,
        id_type="cin",
        id_number="12345678",
        documents={"id_front": image(), "id_back": image()},
    )
    client.force_login(superuser)
    url = reverse("admin:kyc_kycprofile_changelist")
    profile = KYCProfile.objects.get(user=player)
    assert client.get(reverse("admin:kyc_kycprofile_change", args=[profile.pk])).status_code == 200
    client.post(url, {"action": "approve", "_selected_action": [profile.pk]})
    profile.refresh_from_db()
    assert profile.level == 1
    client.post(url, {"action": "reject", "_selected_action": [profile.pk]})  # plus en attente
    profile.refresh_from_db()
    assert profile.status == "approved"
