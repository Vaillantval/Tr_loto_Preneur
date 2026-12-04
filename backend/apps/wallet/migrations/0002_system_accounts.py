from django.db import migrations

ACCOUNTS = [
    ("plopplop_balance", "Solde marchand PlopPlop", "asset"),
    ("draw_sales", "Ventes de billets à ventiler", "liability"),
    ("prize_provision", "Provision pour gains", "liability"),
    ("fund", "Fonds LotoPreneur", "liability"),
    ("taxes", "Taxes à reverser", "liability"),
    ("operations", "Exploitation de l'opérateur", "revenue"),
    ("reserve", "Réserve", "liability"),
    ("operator_contributions", "Apports de l'opérateur", "liability"),
]


def seed(apps, schema_editor):
    LedgerAccount = apps.get_model("wallet", "LedgerAccount")
    for code, name, kind in ACCOUNTS:
        LedgerAccount.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})


def unseed(apps, schema_editor):
    apps.get_model("wallet", "LedgerAccount").objects.filter(
        code__in=[a[0] for a in ACCOUNTS], lines__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("wallet", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
