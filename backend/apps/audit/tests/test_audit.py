import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from apps.audit.models import AppendOnlyError, AuditLog
from apps.audit.services import record, verify_chain
from apps.core.models import Department

pytestmark = pytest.mark.django_db


def test_entries_are_chained(superuser):
    dept = Department.objects.get(code="OUE")
    first = record("test.first", obj=dept, actor=superuser, after={"a": 1})
    second = record("test.second", obj=dept, before={"a": 1}, after={"a": 2})
    assert second.prev_hash == first.hash
    assert first.object_type == "core.Department"
    assert second.actor_repr == "système"
    assert verify_chain() == (True, None)


def test_entries_cannot_be_modified_or_deleted():
    entry = record("test.immutable")
    entry.action = "changed"
    with pytest.raises(AppendOnlyError):
        entry.save()
    with pytest.raises(AppendOnlyError):
        entry.delete()
    with pytest.raises(AppendOnlyError):
        AuditLog.objects.all().update(action="x")
    with pytest.raises(AppendOnlyError):
        AuditLog.objects.all().delete()


def test_tampering_is_detected():
    record("test.one", after={"amount": "100.00"})
    tampered = record("test.two", after={"amount": "200.00"})
    # Modification directe en base, en contournant le modèle
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE audit_auditlog SET after = %s WHERE id = %s",
            ['{"amount": "999.00"}', tampered.pk],
        )
    assert verify_chain() == (False, tampered.pk)
    with pytest.raises(CommandError):
        call_command("verify_audit_chain")
