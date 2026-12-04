"""Grille de notation par défaut (cahier des charges §7.3) et liens de menu publics."""

from decimal import Decimal

from django.db import migrations

CRITERIA = [
    ("Viabilité économique", "Viabilité ekonomik", "Economic viability", 25),
    ("Impact local et emplois", "Enpak lokal ak travay", "Local impact and jobs", 25),
    ("Capacité du porteur", "Kapasite pòtè pwojè a", "Applicant capacity", 20),
    ("Réalisme du budget", "Bidjè a reyalis", "Budget realism", 15),
    ("Innovation", "Inovasyon", "Innovation", 15),
]
LINKS = [
    ("Le Fonds", "Fon an", "The Fund", "/fonds/", 20),
    ("Impact", "Enpak", "Impact", "/impact/", 30),
    ("Partenaires", "Patnè", "Partners", "/partenaires/", 40),
]


def seed(apps, schema_editor):
    grid = apps.get_model("fund", "ScoringGrid").objects.create(name="Grille standard")
    criterion = apps.get_model("fund", "ScoringCriterion")
    for order, (fr, ht, en, weight) in enumerate(CRITERIA):
        criterion.objects.create(grid=grid, label=fr, label_fr=fr, label_ht=ht, label_en=en,
                                 weight=Decimal(weight), max_points=10, order=order)
    menu = apps.get_model("core", "MenuLink")
    for fr, ht, en, url, order in LINKS:
        menu.objects.get_or_create(location="header", url=url, defaults={
            "label": fr, "label_fr": fr, "label_ht": ht, "label_en": en, "order": order})


def unseed(apps, schema_editor):
    apps.get_model("core", "MenuLink").objects.filter(url__in=[link[3] for link in LINKS]).delete()
    apps.get_model("fund", "ScoringGrid").objects.filter(name="Grille standard").delete()


class Migration(migrations.Migration):
    dependencies = [("fund", "0001_initial"), ("core", "0003_platformsettings_deposit_max_and_more")]

    operations = [migrations.RunPython(seed, unseed)]
