import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.exceptions import BusinessError
from apps.core.models import PlatformSettings
from apps.kyc.models import KYCProfile
from apps.payments import services, tasks
from apps.payments.gateway import FakeGateway, GatewayError, WithdrawalResult
from apps.payments.models import Withdrawal, WithdrawalAttempt
from apps.wallet.services import balances, check_ledger, credit_deposit, system_account

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def funded(player):
    credit_deposit(player, D("5000"), "DEP-FUND")
    return player


def withdraw(user, amount="500", recipient=None, method="moncash"):
    return services.request_withdrawal(user, D(amount), method, recipient or user.phone_number)


def clear_cooldown():
    WithdrawalAttempt.objects.update(created_at=timezone.now() - timedelta(minutes=5))


def stub_gateway(**methods):
    gateway = mock.Mock(spec=FakeGateway)
    for name, value in methods.items():
        if isinstance(value, Exception):
            getattr(gateway, name).side_effect = value
        else:
            getattr(gateway, name).return_value = value
    return mock.patch.object(services, "get_gateway", return_value=gateway)


def test_quote_api(auth_client):
    data = auth_client.post(
        "/api/v1/withdrawals/quote/", {"amount": "500", "method": "natcash"}, format="json"
    ).json()
    assert data == {"amount": "500.00", "fee": "12.50", "total": "512.50"}


def test_request_locks_amount_plus_fee(funded):
    withdrawal = withdraw(funded)
    assert withdrawal.status == "queued" and withdrawal.estimated_fee == D("12.50")
    b = balances(funded)
    assert (b.available, b.locked) == (D("4487.50"), D("512.50"))
    assert services.queue_position(withdrawal) == 1


def test_request_validations(funded, superuser):
    platform = PlatformSettings.load()
    with pytest.raises(BusinessError, match="disponible"):
        withdraw(funded, method="kashpaw")
    with pytest.raises(BusinessError) as exc:
        withdraw(funded, recipient="123")
    assert exc.value.code == "invalid_recipient"
    with pytest.raises(BusinessError) as exc:
        withdraw(funded, amount="50")
    assert exc.value.code == "amount_out_of_range"
    platform.withdrawal_daily_max = D("800")
    platform.save()
    withdraw(funded, amount="500")
    with pytest.raises(BusinessError) as exc:
        withdraw(funded, amount="400")
    assert exc.value.code == "daily_limit_reached"
    platform.withdrawal_daily_max = D("100000")
    platform.kyc_level_required_for_withdrawal = 1
    platform.save()
    with pytest.raises(BusinessError) as exc:
        withdraw(funded)
    assert exc.value.code == "kyc_required"
    KYCProfile.objects.create(user=funded, level=1)
    with pytest.raises(BusinessError) as exc:
        withdraw(funded, amount="49000")
    assert exc.value.code == "insufficient_funds"


def test_other_recipient_is_audited(funded):
    withdraw(funded, recipient="50938887766")
    assert AuditLog.objects.filter(action="withdrawal.other_recipient").exists()


def test_success_settles_with_real_fee(funded):
    withdrawal = withdraw(funded)
    done = services.process_next_withdrawal()
    assert done.pk == withdrawal.pk and done.status == "succeeded"
    assert done.actual_fee == D("12.50") and done.settle_entry_id
    b = balances(funded)
    assert (b.available, b.locked) == (D("4487.50"), D("0"))
    assert system_account("plopplop_balance").balance() == D("5000") - D("512.50")
    assert check_ledger() == []


def test_lower_real_fee_is_refunded(funded):
    withdrawal = withdraw(funded)
    result = WithdrawalResult(status="success", transaction_id="T1", fee=D("10"), total=D("510"))
    with stub_gateway(withdraw=result):
        done = services.process_next_withdrawal()
    assert done.actual_fee == D("10")
    assert balances(funded).available == D("4490")
    assert withdrawal.reference in done.reference


def test_failed_transfer_releases_funds(funded):
    withdrawal = withdraw(funded, recipient="50937110000")  # échec simulé
    done = services.process_next_withdrawal()
    assert done.status == "failed" and done.pk == withdrawal.pk
    assert balances(funded).available == D("5000")


def test_cooldown_between_sends(funded):
    first, second = withdraw(funded), withdraw(funded, amount="200")
    assert services.process_next_withdrawal().pk == first.pk
    assert services.process_next_withdrawal() is None  # moins de 125 s
    assert services.queue_position(Withdrawal.objects.get(pk=second.pk)) == 1
    clear_cooldown()
    assert services.process_next_withdrawal().pk == second.pk
    assert services.process_next_withdrawal() is None  # file vide


def test_insufficient_merchant_balance_suspends_queue(funded):
    withdrawal = withdraw(funded)
    result = WithdrawalResult(status="error", error_code="INSUFFICIENT_BALANCE")
    with stub_gateway(withdraw=result):
        done = services.process_next_withdrawal()
    assert done.status == "queued" and done.attempts == 0
    assert AuditLog.objects.filter(action="payments.merchant_balance_low").exists()
    clear_cooldown()
    assert services.process_next_withdrawal() is None  # suspendu
    cache.delete(services.LOW_BALANCE_KEY)
    assert services.process_next_withdrawal().pk == withdrawal.pk


def test_cooldown_error_requeues(funded):
    withdraw(funded)
    with stub_gateway(withdraw=WithdrawalResult(status="error", error_code="WITHDRAWAL_COOLDOWN")):
        assert services.process_next_withdrawal().status == "queued"


def test_duplicate_reference_is_verified_not_resent(funded):
    withdraw(funded)
    with stub_gateway(
        withdraw=WithdrawalResult(status="error", error_code="DUPLICATE_REFERENCE"),
        verify_withdrawal=WithdrawalResult(status="success", total=D("512.50")),
    ):
        assert services.process_next_withdrawal().status == "succeeded"


def test_pending_then_verified(funded):
    withdrawal = withdraw(funded)
    with stub_gateway(withdraw=WithdrawalResult(status="pending", transaction_id="T9")):
        assert services.process_next_withdrawal().status == "sent"
    with stub_gateway(verify_withdrawal=WithdrawalResult(status="pending")):
        assert services.verify_sent_withdrawals() == 1
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "sent"
    with stub_gateway(verify_withdrawal=WithdrawalResult(status="refunded")):
        tasks.verify_sent_withdrawals()
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "failed"
    assert balances(funded).available == D("5000")


def test_uncertain_timeout_is_never_resent_blindly(funded):
    withdrawal = withdraw(funded)
    with stub_gateway(withdraw=GatewayError("délai", code="timeout", uncertain=True)):
        assert services.process_next_withdrawal().status == "sent"
    with stub_gateway(verify_withdrawal=WithdrawalResult(status="not_found")):
        services.verify_sent_withdrawals()
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "queued"  # jamais arrivé
    with stub_gateway(verify_withdrawal=GatewayError("x")):
        unchanged = services.verify_withdrawal(Withdrawal.objects.get(pk=withdrawal.pk))
    assert unchanged.status == "queued"


def test_errors_retry_then_fail(funded, settings):
    settings.WITHDRAWAL_MAX_ATTEMPTS = 2
    withdrawal = withdraw(funded)
    with stub_gateway(withdraw=GatewayError("injoignable")):
        assert services.process_next_withdrawal().status == "queued"
        clear_cooldown()
        assert services.process_next_withdrawal().status == "failed"
    with stub_gateway(withdraw=WithdrawalResult(status="error", error_code="AUTRE")):
        other = withdraw(funded, amount="100")
        clear_cooldown()
        assert services.process_next_withdrawal().status == "queued"
    assert Withdrawal.objects.get(pk=withdrawal.pk).failure_reason == "injoignable"
    assert other.pk


def test_stale_sending_becomes_sent(funded):
    withdrawal = withdraw(funded)
    Withdrawal.objects.filter(pk=withdrawal.pk).update(
        status="sending", sent_at=timezone.now() - timedelta(minutes=30)
    )
    with stub_gateway(verify_withdrawal=WithdrawalResult(status="pending")):
        services.verify_sent_withdrawals()
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "sent"


def test_cancel_only_queued(funded, superuser):
    withdrawal = withdraw(funded)
    services.cancel_withdrawal(withdrawal, superuser, "Demande du joueur")
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "cancelled"
    assert balances(funded).available == D("5000")
    with pytest.raises(BusinessError):
        services.cancel_withdrawal(withdrawal, superuser, "encore")


def test_merchant_balance_check(funded):
    withdraw(funded)
    with stub_gateway(balance=D("100")):
        assert services.check_merchant_balance() == D("100")
    assert cache.get(services.LOW_BALANCE_KEY)
    with stub_gateway(balance=D("100000")):
        assert tasks.check_merchant_balance() == "100000"
    assert not cache.get(services.LOW_BALANCE_KEY)
    with stub_gateway(balance=GatewayError("x")):
        assert services.check_merchant_balance() is None


def test_queue_tick_task(funded):
    withdrawal = withdraw(funded)
    assert tasks.withdrawal_queue_tick() == "ok"
    assert Withdrawal.objects.get(pk=withdrawal.pk).status == "succeeded"
    cache.add(services.QUEUE_LOCK_KEY, "1")
    assert tasks.withdrawal_queue_tick() == "locked"


def test_withdrawal_api(auth_client, funded):
    response = auth_client.post(
        "/api/v1/withdrawals/",
        {"amount": "500", "method": "natcash", "recipient": funded.phone_number},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["status"] == "queued" and data["queue_position"] == 1
    assert data["fee"] == "12.50" and "••••" in data["recipient"]
    listing = auth_client.get("/api/v1/withdrawals/").json()["results"]
    assert [w["id"] for w in listing] == [data["id"]]
    assert auth_client.get(f"/api/v1/withdrawals/{data['id']}/").status_code == 200
    missing_key = auth_client.post(
        "/api/v1/withdrawals/",
        {"amount": "500", "method": "natcash", "recipient": funded.phone_number},
        format="json",
    )
    assert missing_key.json()["code"] == "idempotency_key_required"


def test_withdrawal_of_another_player_is_hidden(auth_client, make_player):
    other = make_player()
    credit_deposit(other, D("1000"), "DEP-OTHER")
    withdrawal = withdraw(other)
    assert auth_client.get(f"/api/v1/withdrawals/{withdrawal.public_id}/").status_code == 404


def test_withdrawal_admin_actions(client, superuser, funded):
    client.force_login(superuser)
    url = reverse("admin:payments_withdrawal_changelist")
    queued = withdraw(funded)
    client.post(url, {"action": "cancel_queued", "_selected_action": [queued.pk]})
    assert Withdrawal.objects.get(pk=queued.pk).status == "cancelled"
    client.post(url, {"action": "cancel_queued", "_selected_action": [queued.pk]})  # refusé

    sent = withdraw(funded, amount="200")
    Withdrawal.objects.filter(pk=sent.pk).update(status="sent")
    with stub_gateway(verify_withdrawal=WithdrawalResult(status="pending")):
        client.post(url, {"action": "verify_now", "_selected_action": [sent.pk]})
    client.post(url, {"action": "mark_failed", "_selected_action": [sent.pk]})
    assert Withdrawal.objects.get(pk=sent.pk).status == "failed"
    assert AuditLog.objects.filter(action="withdrawal.marked_failed").exists()
    assert (
        client.get(reverse("admin:payments_withdrawal_change", args=[sent.pk])).status_code == 200
    )
    assert client.get(reverse("admin:payments_withdrawalfeerule_changelist")).status_code == 200
    assert balances(funded).locked == D("0")
