import json
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.core.models import IdempotencyKey, PlatformSettings
from apps.payments import services
from apps.payments.gateway import FakeGateway, GatewayError, PaymentStatus, webhook_signature
from apps.payments.models import Deposit, PaymentWebhookEvent
from apps.payments.tasks import reconcile_deposits
from apps.wallet.services import balances

pytestmark = pytest.mark.django_db
D = Decimal


def post_deposit(client, amount="500", method="moncash", key=None):
    return client.post(
        "/api/v1/deposits/",
        {"amount": amount, "method": method},
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()),
    )


def test_create_deposit_returns_payment_url(auth_client, player):
    response = post_deposit(auth_client)
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["status"] == "pending"
    assert data["payment_url"].startswith("http://testserver/paiement/demo/DEP-")
    deposit = Deposit.objects.get(public_id=data["id"])
    assert deposit.user == player and deposit.gateway == "fake"


def test_idempotency_key_required_and_replayed(auth_client):
    response = auth_client.post(
        "/api/v1/deposits/", {"amount": "500", "method": "moncash"}, format="json"
    )
    assert response.json()["code"] == "idempotency_key_required"
    first = post_deposit(auth_client, key="cle-1")
    again = post_deposit(auth_client, key="cle-1")
    assert again.json()["id"] == first.json()["id"]
    assert again["Idempotent-Replay"] == "true"
    assert Deposit.objects.count() == 1
    other = post_deposit(auth_client, amount="600", key="cle-1")
    assert other.status_code == 422 and other.json()["code"] == "idempotency_key_reused"
    IdempotencyKey.objects.filter(key="cle-1").update(status_code=None)
    assert post_deposit(auth_client, key="cle-1").status_code == 409


def test_failed_request_frees_the_idempotency_key(auth_client):
    assert post_deposit(auth_client, amount="5", key="cle-2").status_code == 400
    assert not IdempotencyKey.objects.filter(key="cle-2").exists()


def test_deposit_validation(auth_client, player):
    platform = PlatformSettings.load()
    platform.enabled_payment_methods = ["natcash"]
    platform.save()
    assert post_deposit(auth_client, method="moncash").json()["code"] == "method_unavailable"
    assert post_deposit(auth_client, method="all").status_code == 201
    assert post_deposit(auth_client, amount="10", method="natcash").json()["code"] == (
        "amount_out_of_range"
    )
    assert post_deposit(auth_client, amount="200000", method="natcash").json()["code"] == (
        "amount_out_of_range"
    )
    player.self_excluded_until = timezone.now() + timedelta(days=7)
    player.save()
    response = post_deposit(auth_client, method="natcash")
    assert response.status_code == 403 and response.json()["code"] == "self_excluded"


def test_gateway_outage(auth_client):
    with mock.patch.object(FakeGateway, "create_payment", side_effect=GatewayError("down")):
        response = post_deposit(auth_client)
    assert response.status_code == 502 and response.json()["code"] == "payment_unavailable"
    assert Deposit.objects.get().status == "failed"


def test_detail_confirms_once_paid(auth_client, player):
    deposit_id = post_deposit(auth_client).json()["id"]
    deposit = Deposit.objects.get(public_id=deposit_id)
    assert auth_client.get(f"/api/v1/deposits/{deposit_id}/").json()["status"] == "pending"
    FakeGateway().mark_paid(deposit.reference)
    # Vérification limitée à une fois toutes les 10 s
    assert auth_client.get(f"/api/v1/deposits/{deposit_id}/").json()["status"] == "pending"
    Deposit.objects.filter(pk=deposit.pk).update(last_checked_at=None)
    data = auth_client.get(f"/api/v1/deposits/{deposit_id}/").json()
    assert data["status"] == "confirmed" and data["confirmed_at"]
    assert balances(player).available == D("500")
    services.confirm_deposit(Deposit.objects.get(pk=deposit.pk))
    assert balances(player).available == D("500")  # jamais crédité deux fois


def test_deposit_of_another_player_is_hidden(auth_client, make_player):
    other = make_player()
    deposit = services.create_deposit(other, D("100"), "moncash")
    assert auth_client.get(f"/api/v1/deposits/{deposit.public_id}/").status_code == 404


def test_amount_mismatch_is_flagged_not_credited(player):
    deposit = services.create_deposit(player, D("500"), "moncash")
    with mock.patch.object(
        FakeGateway,
        "verify_payment",
        return_value=PaymentStatus(paid=True, amount=D("50"), transaction_id="T"),
    ):
        deposit = services.confirm_deposit(deposit)
    assert deposit.status == "anomaly"
    assert balances(player).available == D("0")


def test_verify_outage_keeps_deposit_pending(player):
    deposit = services.create_deposit(player, D("100"), "moncash")
    with mock.patch.object(FakeGateway, "verify_payment", side_effect=GatewayError("x")):
        assert services.confirm_deposit(deposit).status == "pending"


@override_settings(PLOPPLOP_CLIENT_SECRET="secret-64")
def test_signed_webhook_confirms_deposit(api_client, player, django_capture_on_commit_callbacks):
    deposit = services.create_deposit(player, D("300"), "moncash")
    FakeGateway().mark_paid(deposit.reference)
    body = json.dumps(
        {
            "event": "transaction.status_changed",
            "transaction": {
                "reference_id": deposit.reference,
                "old_status": "no",
                "new_status": "ok",
            },
        }
    ).encode()
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(
            "/api/v1/webhooks/plopplop/",
            body,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=webhook_signature(body, "secret-64"),
        )
    assert response.status_code == 200
    event = PaymentWebhookEvent.objects.get()
    assert event.signature_valid and event.status == "processed"
    deposit.refresh_from_db()
    assert deposit.status == "confirmed"
    assert balances(player).available == D("300")
    assert services.process_webhook(event.pk).status == "processed"  # rejeu sans effet


@override_settings(PLOPPLOP_CLIENT_SECRET="secret-64")
def test_unsigned_or_unknown_webhooks(api_client, player, django_capture_on_commit_callbacks):
    deposit = services.create_deposit(player, D("300"), "moncash")
    FakeGateway().mark_paid(deposit.reference)
    body = json.dumps(
        {"event": "transaction.status_changed", "transaction": {"reference_id": deposit.reference}}
    ).encode()
    bad = api_client.post(
        "/api/v1/webhooks/plopplop/",
        body,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE="sha256=faux",
    )
    assert bad.status_code == 401
    assert PaymentWebhookEvent.objects.get().status == "rejected"
    deposit.refresh_from_db()
    assert deposit.status == "pending"

    unknown = json.dumps(
        {"event": "transaction.status_changed", "transaction": {"reference_id": "AUTRE"}}
    ).encode()
    with django_capture_on_commit_callbacks(execute=True):
        api_client.post(
            "/api/v1/webhooks/plopplop/",
            unknown,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=webhook_signature(unknown, "secret-64"),
        )
    assert PaymentWebhookEvent.objects.get(reference="AUTRE").status == "ignored"

    garbage = b"pas du json"
    with django_capture_on_commit_callbacks(execute=True):
        api_client.post(
            "/api/v1/webhooks/plopplop/",
            garbage,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=webhook_signature(garbage, "secret-64"),
        )
    assert PaymentWebhookEvent.objects.get(reference="").status == "ignored"


def test_webhook_processing_error_is_recorded(player):
    deposit = services.create_deposit(player, D("100"), "moncash")
    event = PaymentWebhookEvent.objects.create(
        event="transaction.status_changed",
        reference=deposit.reference,
        body="{}",
        signature_valid=True,
    )
    with mock.patch.object(services, "confirm_deposit", side_effect=RuntimeError("boom")):
        assert services.process_webhook(event.pk).status == "error"


def test_reconciliation_confirms_and_expires(player):
    paid = services.create_deposit(player, D("100"), "moncash")
    unpaid = services.create_deposit(player, D("200"), "moncash")
    old = services.create_deposit(player, D("300"), "moncash")
    FakeGateway().mark_paid(paid.reference)
    Deposit.objects.filter(pk__in=[paid.pk, unpaid.pk]).update(
        created_at=timezone.now() - timedelta(minutes=5)
    )
    Deposit.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=25))
    assert reconcile_deposits() == {"checked": 2, "confirmed": 1}
    statuses = dict(Deposit.objects.values_list("pk", "status"))
    assert statuses == {paid.pk: "confirmed", unpaid.pk: "pending", old.pk: "expired"}


def test_return_page_never_trusts_status_param(client, player):
    deposit = services.create_deposit(player, D("100"), "moncash")
    page = client.get(f"/paiement/retour/?statut=ok&refference_id={deposit.reference}")
    assert page.context["deposit"].status == "pending"
    assert "Paiement en cours" in page.content.decode()
    FakeGateway().mark_paid(deposit.reference)
    Deposit.objects.filter(pk=deposit.pk).update(last_checked_at=None)
    page = client.get(f"/paiement/retour/?id_transaction={deposit.transaction_id}")
    assert "Paiement confirmé" in page.content.decode()
    assert "introuvable" in client.get("/paiement/retour/?refference_id=X").content.decode()


def test_demo_checkout_pay_and_cancel(client, player):
    deposit = services.create_deposit(player, D("100"), "moncash")
    url = f"/paiement/demo/{deposit.reference}/"
    assert client.get(url).status_code == 200
    cancel = client.post(url, {"action": "cancel"})
    assert cancel.status_code == 302 and "refference_id" in cancel.url
    assert services.confirm_deposit(deposit).status == "pending"
    client.post(url, {"action": "pay"})
    deposit.refresh_from_db()
    assert deposit.status == "confirmed"
    assert client.get("/paiement/demo/INCONNU/").status_code == 404
    with override_settings(IS_DEMO_ENVIRONMENT=False):
        assert client.get(url).status_code == 404


def test_deposit_admin_verify_action(client, superuser, player):
    from django.urls import reverse

    deposit = services.create_deposit(player, D("100"), "moncash")
    FakeGateway().mark_paid(deposit.reference)
    client.force_login(superuser)
    url = reverse("admin:payments_deposit_changelist")
    client.post(url, {"action": "verify_now", "_selected_action": [deposit.pk]})
    deposit.refresh_from_db()
    assert deposit.status == "confirmed"
    assert (
        client.get(reverse("admin:payments_deposit_change", args=[deposit.pk])).status_code == 200
    )
    assert client.get(reverse("admin:payments_paymentwebhookevent_changelist")).status_code == 200
