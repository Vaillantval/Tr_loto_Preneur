from datetime import UTC, datetime
from decimal import Decimal

from django.db import migrations


def seed(apps, schema_editor):
    # Taux PROVISOIRES (point ouvert du cahier des charges) : à remplacer dans l'admin par une
    # nouvelle règle avant la mise en production.
    Rule = apps.get_model("accounting", "RevenueSplitRule")
    if not Rule.objects.exists():
        Rule.objects.create(
            name="Répartition provisoire (à valider)",
            valid_from=datetime(2026, 1, 1, tzinfo=UTC),
            prize_pct=Decimal("50"), fund_pct=Decimal("25"), taxes_pct=Decimal("10"),
            operations_pct=Decimal("10"), reserve_pct=Decimal("5"),
        )


def unseed(apps, schema_editor):
    apps.get_model("accounting", "RevenueSplitRule").objects.filter(
        name="Répartition provisoire (à valider)").delete()


class Migration(migrations.Migration):
    dependencies = [("accounting", "0002_initial")]
    operations = [migrations.RunPython(seed, unseed)]
