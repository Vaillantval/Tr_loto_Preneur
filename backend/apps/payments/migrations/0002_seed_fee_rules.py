from decimal import Decimal

from django.db import migrations


def seed(apps, schema_editor):
    # Estimation tirée de l'exemple de la documentation PlopPlop (500 HTG → 12,50 HTG de frais).
    # À ajuster dans l'admin selon la grille réelle communiquée par PlopPlop.
    Rule = apps.get_model("payments", "WithdrawalFeeRule")
    for method in ("moncash", "natcash"):
        Rule.objects.get_or_create(method=method, defaults={"rate_percent": Decimal("2.50")})


def unseed(apps, schema_editor):
    apps.get_model("payments", "WithdrawalFeeRule").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("payments", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
