from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model("wallet", "LedgerAccount").objects.get_or_create(
        code="payouts_locked",
        defaults={"name": "Décaissements du Fonds en cours d'envoi", "kind": "liability"})


def unseed(apps, schema_editor):
    apps.get_model("wallet", "LedgerAccount").objects.filter(
        code="payouts_locked", lines__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("wallet", "0004_alter_ledgerentry_kind")]
    operations = [migrations.RunPython(seed, unseed)]
