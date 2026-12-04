import json
from decimal import Decimal

import pytest
import requests
import responses
from django.test import override_settings

from apps.payments.gateway import (
    FakeGateway,
    GatewayError,
    PlopPlopGateway,
    format_amount,
    get_gateway,
    verify_webhook_signature,
    webhook_signature,
    withdrawal_signature,
)

BASE = "https://plop.test/"
PROD = {
    "IS_DEMO_ENVIRONMENT": False,
    "PLOPPLOP_BASE_URL": BASE,
    "PLOPPLOP_CLIENT_ID": "pp_123",
    "PLOPPLOP_CLIENT_SECRET": "secret-64",
}


@pytest.mark.parametrize(
    "value, expected",
    [
        ("500", "500"),
        ("500.00", "500"),
        ("512.50", "512.5"),
        ("0.05", "0.05"),
        ("1000", "1000"),
        ("12.345", "12.35"),
    ],
)
def test_format_amount(value, expected):
    assert format_amount(Decimal(value)) == expected


def test_withdrawal_signature_matches_documented_formula():
    # HMAC-SHA256("amount|method|recipient|reference|timestamp", client_secret)
    assert withdrawal_signature(
        Decimal("500.00"), "natcash", "50912345678", "WD-1", 1715691234, "secret-64"
    ) == ("91f4174f5b1417e19108ec6e754f8a6681f174d4bdc2d44c010aab85435295ed")
    assert withdrawal_signature(
        Decimal("512.50"), "moncash", "50912345678", "WD-2", 1715691234, "secret-64"
    ) == ("2be764e7ac1814a85cda5645347d62510fb766fd0ee7007c2c32728a3c064bda")


@override_settings(PLOPPLOP_CLIENT_SECRET="secret-64")
def test_webhook_signature_verification():
    body = b'{"event":"transaction.status_changed"}'
    assert verify_webhook_signature(body, webhook_signature(body, "secret-64"))
    assert not verify_webhook_signature(body, webhook_signature(body, "autre"))
    assert not verify_webhook_signature(body, "")
    with override_settings(PLOPPLOP_CLIENT_SECRET=""):
        assert not verify_webhook_signature(body, webhook_signature(body, ""))


def test_get_gateway_by_environment():
    with override_settings(IS_DEMO_ENVIRONMENT=True):
        assert isinstance(get_gateway(), FakeGateway)
    with override_settings(**PROD):
        assert isinstance(get_gateway(), PlopPlopGateway)
    with override_settings(**{**PROD, "PLOPPLOP_CLIENT_SECRET": ""}), pytest.raises(GatewayError):
        get_gateway()


@responses.activate
@override_settings(**PROD)
def test_create_and_verify_payment():
    responses.post(
        BASE + "api/paiement-marchand",
        json={
            "status": True,
            "message": "success",
            "url": "https://pay.test/x",
            "transaction_id": "173763124912345",
        },
    )
    created = PlopPlopGateway().create_payment("DEP-1", Decimal("250.00"), "moncash")
    assert created.transaction_id == "173763124912345" and created.url == "https://pay.test/x"
    sent = json.loads(responses.calls[0].request.body)
    assert sent == {
        "client_id": "pp_123",
        "refference_id": "DEP-1",
        "montant": 250,
        "payment_method": "moncash",
    }

    responses.post(
        BASE + "api/paiement-verify",
        json={
            "status": True,
            "montant": 250,
            "trans_status": "ok",
            "transaction_id": "17",
            "refference_id": "DEP-1",
            "provider_transac": "7123456789",
            "method": "moncash",
        },
    )
    status = PlopPlopGateway().verify_payment("DEP-1")
    assert (
        status.paid
        and status.amount == Decimal("250")
        and status.provider_reference == ("7123456789")
    )


@responses.activate
@override_settings(**PROD)
def test_payment_errors():
    responses.post(BASE + "api/paiement-marchand", status=404, json={"status": False})
    with pytest.raises(GatewayError):
        PlopPlopGateway().create_payment("DEP-1", Decimal("250"), "moncash")
    responses.post(BASE + "api/paiement-verify", status=404, json={})
    assert PlopPlopGateway().verify_payment("DEP-X").paid is False
    responses.replace(responses.POST, BASE + "api/paiement-verify", status=503, body="oops")
    with pytest.raises(GatewayError):
        PlopPlopGateway().verify_payment("DEP-X")
    responses.replace(
        responses.POST, BASE + "api/paiement-verify", body=requests.ConnectionError("down")
    )
    with pytest.raises(GatewayError) as exc:
        PlopPlopGateway().verify_payment("DEP-X")
    assert exc.value.code == "unreachable" and not exc.value.uncertain


def _auth_ok():
    responses.post(BASE + "api/auth/marchand", json={"success": True, "token": "AUTH"})


def _token_ok():
    responses.post(
        BASE + "api/auth/marchand/withdrawal-token",
        json={"success": True, "withdrawal_token": "WTOKEN"},
    )


@responses.activate
@override_settings(**PROD)
def test_withdraw_success_sends_signed_and_identical_parameters():
    _auth_ok()
    _token_ok()
    responses.post(
        BASE + "api/withdraw/marchand",
        json={
            "success": True,
            "data": {
                "transaction_id": "API_WD_1",
                "amount": 500,
                "fee": 12.5,
                "total": 512.5,
                "status": "success",
            },
        },
    )
    result = PlopPlopGateway().withdraw(
        amount=Decimal("500.00"), method="natcash", recipient="50912345678", reference="WD-1"
    )
    assert (result.status, result.fee, result.total) == (
        "success",
        Decimal("12.5"),
        Decimal("512.5"),
    )
    auth, token, execute = (json.loads(c.request.body) for c in responses.calls)
    assert auth == {"client_id": "pp_123", "client_secret": "secret-64"}
    assert responses.calls[1].request.headers["Authorization"] == "Bearer AUTH"
    assert token["withdrawal_signature"] == withdrawal_signature(
        Decimal("500"), "natcash", "50912345678", "WD-1", token["timestamp"], "secret-64"
    )
    assert token["amount"] == 500
    assert execute == {
        "amount": 500,
        "method": "natcash",
        "recipient": "50912345678",
        "reference": "WD-1",
    }
    assert responses.calls[2].request.headers["Authorization"] == "Bearer WTOKEN"


@responses.activate
@override_settings(**PROD)
@pytest.mark.parametrize(
    "status, body, expected_status, expected_code",
    [
        (
            400,
            {
                "success": False,
                "message": "Numéro invalide",
                "data": {"status": "failed"},
                "error_code": "API_TRANSFER_FAILED",
            },
            "failed",
            "API_TRANSFER_FAILED",
        ),
        (
            400,
            {"success": False, "error_code": "INSUFFICIENT_BALANCE"},
            "error",
            "INSUFFICIENT_BALANCE",
        ),
        (409, {"success": False}, "error", "DUPLICATE_REFERENCE"),
        (429, {"success": False}, "error", "WITHDRAWAL_COOLDOWN"),
    ],
)
def test_withdraw_error_codes(status, body, expected_status, expected_code):
    _auth_ok()
    _token_ok()
    responses.post(BASE + "api/withdraw/marchand", status=status, json=body)
    result = PlopPlopGateway().withdraw(
        amount=Decimal("100"), method="moncash", recipient="50912345678", reference="WD-1"
    )
    assert (result.status, result.error_code) == (expected_status, expected_code)


@responses.activate
@override_settings(**PROD)
def test_withdraw_token_refused_and_timeout_is_uncertain():
    _auth_ok()
    responses.post(
        BASE + "api/auth/marchand/withdrawal-token",
        status=403,
        json={"success": False, "error_code": "INVALID_SIGNATURE"},
    )
    with pytest.raises(GatewayError) as exc:
        PlopPlopGateway().withdraw(
            amount=Decimal("100"), method="moncash", recipient="50912345678", reference="WD-1"
        )
    assert exc.value.code == "INVALID_SIGNATURE" and not exc.value.uncertain

    responses.replace(
        responses.POST,
        BASE + "api/auth/marchand/withdrawal-token",
        json={"success": True, "withdrawal_token": "W"},
    )
    responses.post(BASE + "api/withdraw/marchand", body=requests.Timeout("lent"))
    with pytest.raises(GatewayError) as exc:
        PlopPlopGateway().withdraw(
            amount=Decimal("100"), method="moncash", recipient="50912345678", reference="WD-1"
        )
    assert exc.value.uncertain

    responses.replace(responses.POST, BASE + "api/auth/marchand", status=401, json={})
    with pytest.raises(GatewayError):
        PlopPlopGateway().authenticate()


@responses.activate
@override_settings(**PROD)
def test_verify_withdrawal_and_balance():
    _auth_ok()
    responses.post(
        BASE + "api/withdraw/marchand/verify",
        json={
            "success": True,
            "data": {
                "transaction_id": "1",
                "reference": "WD-1",
                "status": "remboursé",
                "amount": 512.5,
            },
        },
    )
    result = PlopPlopGateway().verify_withdrawal("WD-1")
    assert (result.status, result.total) == ("refunded", Decimal("512.5"))
    responses.replace(responses.POST, BASE + "api/withdraw/marchand/verify", status=404, json={})
    assert PlopPlopGateway().verify_withdrawal("WD-1").status == "not_found"
    responses.replace(responses.POST, BASE + "api/withdraw/marchand/verify", status=500, json={})
    with pytest.raises(GatewayError):
        PlopPlopGateway().verify_withdrawal("WD-1")

    responses.get(
        BASE + "api/marchand/balance",
        json={
            "success": True,
            "data": {"balance": 12500.0, "available_balance": 11800.0, "currency": "HTG"},
        },
    )
    assert PlopPlopGateway().balance() == Decimal("11800.0")
    responses.replace(responses.GET, BASE + "api/marchand/balance", status=401, json={})
    with pytest.raises(GatewayError):
        PlopPlopGateway().balance()


def test_fake_gateway_cycle():
    gateway = FakeGateway()
    created = gateway.create_payment("DEP-F", Decimal("100"), "moncash")
    assert created.url.endswith("/paiement/demo/DEP-F/")
    assert gateway.verify_payment("DEP-F").paid is False
    gateway.mark_paid("DEP-F")
    assert gateway.verify_payment("DEP-F").paid is True
    assert gateway.verify_payment("INCONNU").paid is False
    ok = gateway.withdraw(
        amount=Decimal("200"), method="moncash", recipient="50937111111", reference="WD-F"
    )
    assert (ok.status, ok.fee) == ("success", Decimal("5.00"))
    assert gateway.verify_withdrawal("WD-F").status == "success"
    assert gateway.verify_withdrawal("WD-X").status == "not_found"
    ko = gateway.withdraw(
        amount=Decimal("200"), method="moncash", recipient="50937110000", reference="WD-G"
    )
    assert ko.status == "failed"
    assert gateway.balance() > 0
