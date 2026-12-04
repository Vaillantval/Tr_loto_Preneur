from django.apps import AppConfig


class AccountingConfig(AppConfig):
    name = "apps.accounting"
    label = "accounting"
    verbose_name = "Ventilation des recettes"

    def ready(self):
        from . import services  # noqa: F401 — enregistre le gestionnaire d'abondement
