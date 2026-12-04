from django.apps import AppConfig


class FundConfig(AppConfig):
    name = "apps.fund"
    label = "fund"
    verbose_name = "Fonds LotoPreneur"

    def ready(self):
        from . import services  # noqa: F401 — enregistre les gestionnaires de validation
