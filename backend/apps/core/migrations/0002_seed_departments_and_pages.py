from django.db import migrations

DEPARTMENTS = [
    ("ART", "Artibonite"),
    ("CEN", "Centre"),
    ("GRA", "Grand'Anse"),
    ("NIP", "Nippes"),
    ("NRD", "Nord"),
    ("NRE", "Nord-Est"),
    ("NRO", "Nord-Ouest"),
    ("OUE", "Ouest"),
    ("SUD", "Sud"),
    ("SDE", "Sud-Est"),
]

# Pages créées vides et non publiées : le contenu juridique est rédigé par l'opérateur.
PAGES = [
    ("a-propos", "about", "À propos", "Konsènan nou", "About us"),
    ("conditions-generales", "terms", "Conditions générales", "Kondisyon jeneral",
     "Terms and conditions"),
    ("reglement-du-jeu", "rules", "Règlement du jeu", "Règleman jwèt la", "Game rules"),
    ("confidentialite", "privacy", "Politique de confidentialité", "Konfidansyalite",
     "Privacy policy"),
    ("jeu-responsable", "responsible", "Jeu responsable", "Jwe ak responsablite",
     "Responsible gaming"),
    ("faq", "faq", "Questions fréquentes", "Kesyon yo poze souvan", "FAQ"),
    ("contact", "contact", "Contact", "Kontak", "Contact"),
]


def seed(apps, schema_editor):
    Department = apps.get_model("core", "Department")
    Page = apps.get_model("core", "Page")
    for order, (code, name) in enumerate(DEPARTMENTS, start=1):
        Department.objects.update_or_create(code=code, defaults={"name": name, "order": order})
    for order, (slug, kind, fr, ht, en) in enumerate(PAGES, start=1):
        Page.objects.get_or_create(
            slug=slug,
            defaults={"kind": kind, "title": fr, "title_fr": fr, "title_ht": ht, "title_en": en,
                      "order": order, "is_published": False},
        )


def unseed(apps, schema_editor):
    apps.get_model("core", "Page").objects.filter(slug__in=[p[0] for p in PAGES]).delete()
    apps.get_model("core", "Department").objects.filter(
        code__in=[d[0] for d in DEPARTMENTS]).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
