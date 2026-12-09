"""Recette sécurité (lot 8) : contrôles ASVS niveau 2 automatisés.

Chaque test correspond à une ligne du rapport `docs/recette.md` (section Sécurité).
"""

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.draws import services as draws
from apps.draws.models import Draw
from apps.notifications.services import notify
from apps.payments import services as payments
from apps.wallet.services import credit_deposit

pytestmark = pytest.mark.django_db
SCHEMA_PUBLIC = {
    "app-version/",
    "config/",
    "departments/",
    "draws/",
    "fund/calls/",
    "fund/stories/",
    "impact/",
    "pages/",
    "sponsors/",
}


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def victim(make_player):
    return make_player(email="victime@example.com")


@pytest.fixture
def attacker(make_player):
    return make_player()


@pytest.fixture
def open_draw(db):
    now = timezone.now()
    draw = Draw.objects.create(
        name="Tirage sécurité",
        ticket_price=Decimal("25"),
        prize_type="percent",
        prize_percent=Decimal("50"),
        winners_count=1,
        sales_open_at=now - timedelta(hours=1),
        sales_close_at=now + timedelta(hours=1),
        draw_at=now + timedelta(hours=2),
        status=Draw.Status.SCHEDULED,
    )
    return draws.open_sales(draw)


# --- Contrôle d'accès : aucune ressource d'un joueur n'est lisible par un autre (IDOR) --------


def test_no_idor_on_player_resources(victim, attacker, open_draw, send_now):
    credit_deposit(victim, Decimal("1000"), "DEP-SEC-1")
    deposit = payments.create_deposit(victim, Decimal("500"), "moncash")
    order, _deposit = draws.purchase(victim, open_draw, 2)
    ticket = order.tickets.first()
    withdrawal = payments.request_withdrawal(victim, Decimal("100"), "moncash", victim.phone_number)
    note = notify("deposit.confirmed", victim, {"amount": "1"})[0]
    thief = client_for(attacker)
    for url in [
        f"/api/v1/deposits/{deposit.public_id}/",
        f"/api/v1/orders/{order.public_id}/",
        f"/api/v1/tickets/{ticket.code}/",
        f"/api/v1/withdrawals/{withdrawal.public_id}/",
    ]:
        assert thief.get(url).status_code == 404, url
    for path in ["tickets/", "prizes/", "withdrawals/", "wallet/transactions/", "notifications/"]:
        body = thief.get(f"/api/v1/{path}").json()
        assert body["results"] == [], path
    thief.post(f"/api/v1/notifications/{note.pk}/read/")
    note.refresh_from_db()
    assert note.read_at is None
    assert thief.get("/api/v1/wallet/").json()["total"] == "0.00"


def test_no_idor_on_fund_applications(victim, attacker, db):
    from apps.fund.models import Application, FundCall, ScoringGrid

    now = timezone.now()
    call = FundCall.objects.create(
        title="A",
        description="B",
        opens_at=now - timedelta(days=1),
        closes_at=now + timedelta(days=1),
        envelope=1000,
        max_amount_per_project=500,
        grid=ScoringGrid.objects.first(),
        is_published=True,
    )
    application = Application.objects.create(
        call=call,
        applicant=victim,
        department=victim.department,
        project_name="Secret",
        sector="trade",
    )
    thief = client_for(attacker)
    base = f"/api/v1/fund/applications/{application.public_id}/"
    assert thief.get(base).status_code == 404
    assert thief.patch(base, {"project_name": "Volé"}, format="json").status_code == 404
    assert thief.post(f"{base}submit/").status_code == 404
    pdf = SimpleUploadedFile("a.pdf", b"%PDF-1.4", content_type="application/pdf")
    assert thief.post(f"{base}documents/", {"kind": "id", "file": pdf}).status_code == 404
    assert thief.get("/api/v1/fund/applications/").json() == []
    application.refresh_from_db()
    assert application.project_name == "Secret"


def test_every_private_endpoint_requires_authentication():
    """Toute route de l'API hors liste publique répond 401 sans jeton."""
    anonymous = APIClient()
    checked = 0
    for pattern in _api_routes():
        path = pattern.replace("<uuid:public_id>", "00000000-0000-0000-0000-000000000000")
        path = path.replace("<int:pk>", "1").replace("<str:code>", "X").replace("<slug:slug>", "x")
        if any(path.startswith(p) for p in SCHEMA_PUBLIC) or path.startswith("auth/"):
            continue
        for method in ("get", "post"):
            status = getattr(anonymous, method)(f"/api/v1/{path}").status_code
            assert status in {401, 405}, (method, path, status)
        checked += 1
    assert checked >= 20


def _api_routes():
    from config import api_urls

    def walk(patterns, prefix=""):
        for p in patterns:
            route = prefix + str(p.pattern)
            if hasattr(p, "url_patterns"):
                yield from walk(p.url_patterns, route)
            else:
                yield route

    return list(walk(api_urls.urlpatterns))


def test_unpublished_draws_and_secret_seed_are_hidden(open_draw, api_client):
    draft = Draw.objects.create(
        name="Brouillon",
        ticket_price=Decimal("25"),
        prize_type="percent",
        prize_percent=Decimal("50"),
        winners_count=1,
        sales_open_at=timezone.now(),
        sales_close_at=timezone.now() + timedelta(hours=1),
        draw_at=timezone.now() + timedelta(hours=2),
    )
    assert api_client.get(f"/api/v1/draws/{draft.public_id}/").status_code == 404
    ids = [d["id"] for d in api_client.get("/api/v1/draws/?status=draft").json()["results"]]
    assert str(draft.public_id) not in ids
    proof = api_client.get(f"/api/v1/draws/{open_draw.public_id}/proof/").json()
    secret = open_draw.result.seed_secret if hasattr(open_draw, "result") else None
    assert "seed_secret" not in proof or not proof["seed_secret"]
    if secret:
        assert secret not in json.dumps(proof)
    results = api_client.get(f"/api/v1/draws/{open_draw.public_id}/results/")
    assert results.status_code in {404, 409} or results.json().get("winners") in (None, [])


# --- Back-office : rôles ---------------------------------------------------------------------


def test_back_office_requires_staff_and_respects_roles(client, make_player, django_user_model):
    player = make_player()
    client.force_login(player)
    assert client.get("/gestion/").status_code == 302  # renvoyé vers la connexion
    auditor = django_user_model.objects.create_user("50937811111", "x", is_staff=True)
    auditor.groups.add(Group.objects.get(name="auditor"))
    client.force_login(auditor)
    assert client.get("/gestion/").status_code == 200
    for url in [
        "/gestion/wallet/ledgerentry/add/",
        "/gestion/audit/auditlog/1/delete/",
        "/gestion/core/platformsettings/",
        "/gestion/accounts/user/add/",
    ]:
        assert client.get(url).status_code in {302, 403, 404}, url


# --- Authentification ------------------------------------------------------------------------


def test_refresh_token_is_revoked_at_logout(make_player, api_client):
    make_player(phone="50937822222", password="Motdepasse-2026")
    tokens = api_client.post(
        "/api/v1/auth/login/",
        {"phone_number": "50937822222", "password": "Motdepasse-2026"},
        format="json",
    ).json()["tokens"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api_client.post(
        "/api/v1/auth/logout/", {"refresh": tokens["refresh"]}, format="json"
    ).status_code in {200, 204, 205}
    api_client.credentials()
    again = api_client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert again.status_code == 401


def test_forged_and_expired_tokens_are_rejected(player, api_client, settings):
    from rest_framework_simplejwt.tokens import AccessToken

    token = AccessToken.for_user(player)
    forged = str(token)[:-4] + ("AAAA" if not str(token).endswith("AAAA") else "BBBB")
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert api_client.get("/api/v1/me/").status_code == 401
    token.set_exp(lifetime=-timedelta(seconds=1))
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert api_client.get("/api/v1/me/").status_code == 401


def test_password_policy(api_client):
    response = api_client.post(
        "/api/v1/auth/register/",
        {
            "phone_number": "50937833333",
            "password": "12345678",
            "first_name": "A",
            "last_name": "B",
            "date_of_birth": "1990-01-01",
            "department": "OUE",
            "accept_terms": True,
        },
        format="json",
    )
    assert response.status_code == 400
    assert "password" in response.json()["details"]


@override_settings(THROTTLING_ENABLED=True)
def test_login_is_throttled(api_client):
    cache.clear()
    statuses = [
        api_client.post(
            "/api/v1/auth/login/", {"phone_number": "50937844444", "password": "x"}, format="json"
        ).status_code
        for _ in range(30)
    ]
    assert 429 in statuses
    cache.clear()


# --- Fichiers envoyés --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("page.html", b"<script>alert(1)</script>"),
        ("image.svg", b"<svg onload=alert(1)>"),
        ("faux.pdf", b"MZ\x90\x00 executable"),
        ("photo.png", b"<html>pas une image</html>"),
    ],
)
def test_fund_documents_reject_dangerous_files(make_player, name, content):
    from apps.fund.models import Application, FundCall, ScoringGrid

    user = make_player()
    now = timezone.now()
    call = FundCall.objects.create(
        title="A",
        description="B",
        opens_at=now - timedelta(days=1),
        closes_at=now + timedelta(days=1),
        envelope=1000,
        max_amount_per_project=500,
        grid=ScoringGrid.objects.first(),
        is_published=True,
    )
    application = Application.objects.create(
        call=call,
        applicant=user,
        department=user.department,
        project_name="P",
        sector="trade",
    )
    response = client_for(user).post(
        f"/api/v1/fund/applications/{application.public_id}/documents/",
        {"kind": "business_plan", "file": SimpleUploadedFile(name, content)},
    )
    assert response.status_code == 400, response.content
    assert not application.documents.exists()


def test_kyc_documents_reject_disguised_files(player):
    response = client_for(player).post(
        "/api/v1/me/kyc/",
        {
            "level": 1,
            "id_type": "cin",
            "id_number": "123",
            "id_front": SimpleUploadedFile("cin.jpg", b"<?php system($_GET['c']); ?>"),
        },
    )
    assert response.status_code == 400
    assert "id_front" in str(response.json()["details"])


# --- Injection et XSS -------------------------------------------------------------------------


def test_markdown_is_sanitized():
    from apps.core.markdown import render_markdown

    html = render_markdown(
        "[x](javascript:alert(1)) <script>alert(2)</script> <img src=x onerror=alert(3)>"
        " <iframe src=//evil></iframe>"
    )
    for bad in ("javascript:", "<script", "onerror", "<iframe"):
        assert bad not in html


def test_search_and_filters_resist_injection(api_client, open_draw):
    for payload in ["' OR 1=1 --", "OUE'; DROP TABLE draws_draw; --", "%", "\x00"]:
        response = api_client.get("/api/v1/draws/", {"department": payload, "status": payload})
        assert response.status_code in {200, 400}
    assert Draw.objects.filter(pk=open_draw.pk).exists()


# --- En-têtes et configuration de production -----------------------------------------------


def test_security_headers(client, settings):
    response = client.get("/")
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert "Content-Security-Policy" in response
    csp = response["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in csp and "object-src 'none'" in csp


def test_production_settings_are_hardened():
    text = (Path(__file__).resolve().parents[3] / "config" / "settings" / "prod.py").read_text()
    for setting in [
        "SESSION_COOKIE_SECURE = True",
        "CSRF_COOKIE_SECURE = True",
        "SECURE_HSTS_SECONDS",
        "SECURE_SSL_REDIRECT",
        'SECRET_KEY = env("SECRET_KEY")',
    ]:
        assert setting in text


def test_web_forms_require_csrf(open_draw, player):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    deposit = payments.create_deposit(player, Decimal("500"), "moncash")
    response = client.post(f"/paiement/demo/{deposit.reference}/", {"action": "pay"})
    assert response.status_code == 403
    deposit.refresh_from_db()
    assert deposit.status != "confirmed"


def test_no_secret_in_repository():
    """Aucune clé réelle dans le code (motifs des fournisseurs utilisés)."""
    import re
    import subprocess

    root = Path(__file__).resolve().parents[4]
    patterns = [
        r"sk_live_[0-9a-zA-Z]{16,}",
        r"re_[0-9a-zA-Z]{20,}",
        r"AC[0-9a-f]{32}",
        r"-----BEGIN (RSA )?PRIVATE KEY-----",
        r"AKIA[0-9A-Z]{16}",
        r"\"private_key\":\s*\"-----",
    ]
    found = []
    # Fichiers suivis par git (les builds locaux ignorés ne sont pas publiés) ; sinon tout.
    try:
        listed = (
            subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)  # noqa: S607
            .stdout.decode()
            .split("\0")
        )
        candidates = [root / name for name in listed if name]
    except (OSError, subprocess.CalledProcessError):
        candidates = list(root.rglob("*"))
    for path in candidates:
        if (
            not path.is_file()
            or any(
                p in path.parts
                for p in (".git", "node_modules", ".dart_tool", "build", "venv", ".venv", ".gradle")
            )
            or path.suffix in {".mo", ".png", ".jpg", ".ico", ".jar", ".zip", ".apk", ".jks"}
        ):
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        found += [f"{path}: {m}" for p in patterns for m in re.findall(p, text)]
    assert found == []


def test_private_media_requires_a_valid_unexpired_signature(client, settings, tmp_path):
    from django.core.files.base import ContentFile
    from django.core.files.storage import storages

    from apps.core.storage import SignedFileSystemStorage

    storage = SignedFileSystemStorage(location=tmp_path / "private", base_url="/private/")
    (tmp_path / "secret.txt").write_text("hors du stockage")
    with mock.patch.dict(storages._storages, {"private": storage}):
        name = storage.save("kyc/cin.pdf", ContentFile(b"%PDF-1.4 piece"))
        url = storage.url(name)
        assert url.startswith("/private/kyc/") and "?t=" in url
        response = client.get(url)
        assert response.status_code == 200
        assert response["Cache-Control"] == "private, no-store"
        assert b"".join(response.streaming_content).startswith(b"%PDF")
        assert client.get(f"/private/{name}").status_code == 404
        assert client.get(f"/private/{name}?t=1:faux").status_code == 404
        other = storage.save("kyc/autre.pdf", ContentFile(b"%PDF-1.4 autre"))
        token = url.split("?t=")[1]
        assert client.get(f"/private/{other}?t={token}").status_code == 404
        settings.PRIVATE_URL_MAX_AGE = -1
        assert client.get(url).status_code == 404
        settings.PRIVATE_URL_MAX_AGE = 300
        from apps.core.storage import sign_path

        traversal = "../secret.txt"
        token = ":".join(sign_path(traversal))
        assert client.get(f"/private/{traversal}?t={token}").status_code == 404


def test_public_media_route_does_not_reach_private_files(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (tmp_path / "private_media").mkdir()
    (tmp_path / "private_media" / "cin.pdf").write_bytes(b"%PDF")
    response = client.get("/media/logo.png")
    assert response.status_code == 200
    assert "max-age" in response["Cache-Control"]
    assert client.get("/media/../private_media/cin.pdf").status_code in (400, 404)
    assert client.get("/media/%2e%2e/private_media/cin.pdf").status_code in (400, 404)


def test_private_documents_never_share_the_public_bucket(settings):
    from apps.core.checks import private_storage_not_public

    settings.R2_BUCKET_NAME = "lotopreneur-media"
    settings.R2_PUBLIC_DOMAIN = "media.lotopreneur.ht"
    settings.R2_PRIVATE_BUCKET_NAME = "lotopreneur-media"
    settings.R2_BACKUP_BUCKET_NAME = "lotopreneur-private"
    errors = private_storage_not_public(None)
    assert [e.id for e in errors] == ["core.E001"]
    assert "R2_PRIVATE_BUCKET_NAME" in errors[0].msg
    settings.R2_PRIVATE_BUCKET_NAME = "lotopreneur-private"
    assert private_storage_not_public(None) == []
    settings.R2_PUBLIC_DOMAIN = ""
    settings.R2_PRIVATE_BUCKET_NAME = "lotopreneur-media"
    assert private_storage_not_public(None) == []
