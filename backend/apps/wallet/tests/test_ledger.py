import threading
from decimal import Decimal

import pytest
from django.db import connection, connections

from apps.audit.models import AuditLog
from apps.core.models import PlatformSettings
from apps.wallet import services
from apps.wallet.models import AppendOnlyError, LedgerAccount, LedgerEntry, LedgerLine
from apps.wallet.services import (
    InsufficientFunds,
    Line,
    ReferenceConflict,
    UnbalancedEntry,
    balances,
    check_ledger,
    post_entry,
    system_account,
)
from apps.wallet.tasks import check_ledger_task

pytestmark = pytest.mark.django_db

D = Decimal


def test_system_accounts_exist():
    codes = set(LedgerAccount.objects.values_list("code", flat=True))
    assert {"plopplop_balance", "draw_sales", "prize_provision", "fund", "operations"} <= codes


def test_wallet_created_with_three_player_accounts(player):
    wallet = player.wallet
    assert wallet.available.code == f"user:{player.public_id}:available"
    assert not wallet.available.allow_negative
    assert balances(player).total == D("0")


def test_post_entry_rejects_unbalanced_and_invalid_lines():
    sales, fund = system_account("draw_sales"), system_account("fund")
    with pytest.raises(UnbalancedEntry):
        post_entry("adjustment", "ADJ-1", [Line(sales, debit=D("10")), Line(fund, credit=D("9"))])
    with pytest.raises(UnbalancedEntry):
        post_entry("adjustment", "ADJ-2", [Line(sales, debit=D("10"), credit=D("10"))])
    with pytest.raises(UnbalancedEntry):
        post_entry("adjustment", "ADJ-3", [])
    with pytest.raises(TypeError):
        services.money(10.5)
    assert not LedgerEntry.objects.exists()


def test_post_entry_is_idempotent_and_detects_conflicts(player):
    first = services.credit_deposit(player, D("500"), "DEP-1")
    again = services.credit_deposit(player, D("500"), "DEP-1")
    assert first.pk == again.pk
    assert balances(player).available == D("500")
    with pytest.raises(ReferenceConflict):
        services.credit_prize(player, D("10"), "DEP-1")


def test_purchase_spends_deposits_before_winnings(player):
    services.credit_deposit(player, D("100"), "DEP-1")
    services.credit_prize(player, D("200"), "PRZ-1")
    services.debit_purchase(player, D("150"), "ORD-1")
    b = balances(player)
    assert (b.available, b.winnings) == (D("0"), D("150"))
    assert system_account("draw_sales").balance() == D("150")
    with pytest.raises(InsufficientFunds):
        services.debit_purchase(player, D("151"), "ORD-2")
    assert balances(player).winnings == D("150")


def test_withdrawal_lock_takes_winnings_first_and_release_restores(player):
    services.credit_deposit(player, D("300"), "DEP-1")
    services.credit_prize(player, D("100"), "PRZ-1")
    lock = services.lock_for_withdrawal(player, D("250"), "WD-1-LOCK")
    b = balances(player)
    assert (b.available, b.winnings, b.locked) == (D("150"), D("0"), D("250"))
    services.release_lock(lock, "WD-1-RELEASE")
    b = balances(player)
    assert (b.available, b.winnings, b.locked) == (D("300"), D("100"), D("0"))


def test_deposits_not_withdrawable_when_disabled(player):
    platform = PlatformSettings.load()
    platform.deposit_withdrawable = False
    platform.save()
    services.credit_deposit(player, D("300"), "DEP-1")
    services.credit_prize(player, D("50"), "PRZ-1")
    assert balances(player).withdrawable == D("50")
    with pytest.raises(InsufficientFunds):
        services.lock_for_withdrawal(player, D("60"), "WD-LOCK")


def test_settle_refunds_lower_fees_and_operator_absorbs_higher_fees(make_player):
    alice, bob = make_player(), make_player()
    for user in (alice, bob):
        services.credit_deposit(user, D("1000"), f"DEP-{user.pk}")
    lock_a = services.lock_for_withdrawal(alice, D("525"), "WD-A-LOCK")  # 500 + 25 estimés
    services.settle_withdrawal(lock_a, D("512.50"), "WD-A-SETTLE")
    assert balances(alice).available == D("487.50")
    assert balances(alice).locked == D("0")

    lock_b = services.lock_for_withdrawal(bob, D("510"), "WD-B-LOCK")
    services.settle_withdrawal(lock_b, D("515"), "WD-B-SETTLE")
    assert balances(bob).available == D("490")
    assert system_account("operations").balance() == D("-5")
    assert system_account("plopplop_balance").balance() == D("2000") - D("512.50") - D("515")
    assert check_ledger() == []


def test_refund_returns_to_deposits(player):
    services.credit_deposit(player, D("100"), "DEP-1")
    services.debit_purchase(player, D("100"), "ORD-1")
    services.refund(player, D("100"), "RFD-1")
    assert balances(player).available == D("100")


def test_entries_are_append_only(player):
    entry = services.credit_deposit(player, D("100"), "DEP-1")
    with pytest.raises(AppendOnlyError):
        entry.save()
    with pytest.raises(AppendOnlyError):
        entry.delete()
    with pytest.raises(AppendOnlyError):
        LedgerLine.objects.all().update(credit=D("1"))
    with pytest.raises(AppendOnlyError):
        LedgerEntry.objects.all().delete()


def test_check_ledger_detects_tampering(player):
    services.credit_deposit(player, D("100"), "DEP-1")
    assert check_ledger() == []
    line = LedgerLine.objects.get(account=player.wallet.available)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE wallet_ledgerline SET credit = %s WHERE id = %s", ["900", line.pk])
    problems = check_ledger()
    assert any("déséquilibrée" in p for p in problems)
    assert any("modifiée" in p for p in problems)
    assert check_ledger_task() == len(problems)
    assert AuditLog.objects.filter(action="ledger.check_failed").exists()


def test_check_ledger_detects_balanced_tampering(player):
    services.credit_deposit(player, D("100"), "DEP-1")
    with connection.cursor() as cursor:
        cursor.execute("UPDATE wallet_ledgerline SET credit = credit + 50 WHERE credit > 0")
        cursor.execute("UPDATE wallet_ledgerline SET debit = debit + 50 WHERE debit > 0")
    assert any("modifiée" in p for p in check_ledger())


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_purchases_never_overdraw(make_player):
    player = make_player()
    services.credit_deposit(player, D("100"), "DEP-1")
    results = []

    def buy(i):
        try:
            services.debit_purchase(player, D("80"), f"ORD-{i}")
            results.append("ok")
        except InsufficientFunds:
            results.append("refused")
        finally:
            connections.close_all()

    threads = [threading.Thread(target=buy, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["ok", "refused", "refused", "refused"]
    assert balances(player).available == D("20")


def test_wallet_api(auth_client, player):
    services.credit_deposit(player, D("250"), "DEP-1")
    services.credit_prize(player, D("100"), "PRZ-1")
    data = auth_client.get("/api/v1/wallet/").json()
    assert data == {
        "currency": "HTG",
        "total": "350.00",
        "available": "250.00",
        "winnings": "100.00",
        "locked": "0.00",
        "withdrawable": "350.00",
    }
    txs = auth_client.get("/api/v1/wallet/transactions/").json()["results"]
    assert [t["reference"] for t in txs] == ["PRZ-1", "DEP-1"]
    assert txs[0]["amount"] == "100.00" and txs[0]["bucket"] == "winnings"


def test_wallet_api_requires_auth(api_client):
    assert api_client.get("/api/v1/wallet/").status_code == 401


def test_check_ledger_command(player):
    from django.core.management import call_command

    services.credit_deposit(player, D("100"), "DEP-1")
    call_command("check_ledger")


def test_invalid_amounts_and_replays(player):
    services.credit_deposit(player, D("100"), "DEP-1")
    for func in (services.debit_purchase, services.lock_for_withdrawal):
        with pytest.raises(services.LedgerError):
            func(player, D("0"), "X-0")
    first = services.debit_purchase(player, D("10"), "ORD-1")
    assert services.debit_purchase(player, D("10"), "ORD-1").pk == first.pk
    lock = services.lock_for_withdrawal(player, D("10"), "WD-LOCK")
    assert services.lock_for_withdrawal(player, D("10"), "WD-LOCK").pk == lock.pk
    b = balances(player)
    assert b.spendable == D("80") and b.total == D("90")


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_same_reference_posts_once(make_player):
    player = make_player()
    entries = []

    def deposit():
        try:
            entries.append(services.credit_deposit(player, D("50"), "DEP-RACE").pk)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=deposit) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(entries)) == 1
    assert balances(player).available == D("50")


def test_check_ledger_reports_negative_player_account(player):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    services.credit_deposit(player, D("100"), "DEP-1")
    services.debit_purchase(player, D("100"), "ORD-1")
    with connection.cursor() as cursor:  # dépôt ramené à 40 en base (de façon équilibrée)
        cursor.execute(
            "UPDATE wallet_ledgerline SET credit = CASE WHEN credit > 0 THEN 40 ELSE 0 END, "
            "debit = CASE WHEN debit > 0 THEN 40 ELSE 0 END WHERE entry_id = "
            "(SELECT id FROM wallet_ledgerentry WHERE reference = 'DEP-1')"
        )
    problems = check_ledger()
    assert any("négatif" in p for p in problems)
    with pytest.raises(CommandError):
        call_command("check_ledger")


def test_line_is_append_only_and_readable(player):
    entry = services.credit_deposit(player, D("100"), "DEP-1")
    line = entry.lines.first()
    assert str(line).startswith("plopplop_balance D") and "DEP-1" in str(entry)
    with pytest.raises(AppendOnlyError):
        line.save()
    with pytest.raises(AppendOnlyError):
        line.delete()
    assert str(player.wallet).startswith("Wallet")


def test_wallet_admin_pages(client, superuser, player):
    from django.urls import reverse

    entry = services.credit_deposit(player, D("100"), "DEP-1")
    client.force_login(superuser)
    for url in (
        reverse("admin:wallet_ledgeraccount_changelist"),
        reverse("admin:wallet_ledgerentry_changelist"),
        reverse("admin:wallet_ledgerentry_change", args=[entry.pk]),
        reverse("admin:wallet_wallet_changelist"),
    ):
        assert client.get(url).status_code == 200
    assert (
        client.post(reverse("admin:wallet_ledgerentry_delete", args=[entry.pk])).status_code == 403
    )
