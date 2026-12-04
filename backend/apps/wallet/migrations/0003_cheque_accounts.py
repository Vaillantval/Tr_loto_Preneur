from django.db import migrations

ACCOUNTS = [
    ("cheques_payable", "Chèques de gains émis, non encaissés", "liability"),
    ("bank", "Compte bancaire de l'opérateur", "asset"),
]


def seed(apps, schema_editor):
    LedgerAccount = apps.get_model("wallet", "LedgerAccount")
    for code, name, kind in ACCOUNTS:
        LedgerAccount.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})


def unseed(apps, schema_editor):
    apps.get_model("wallet", "LedgerAccount").objects.filter(
        code__in=[a[0] for a in ACCOUNTS], lines__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("wallet", "0002_system_accounts")]
    operations = [migrations.RunPython(seed, unseed)]
