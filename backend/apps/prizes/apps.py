from django.apps import AppConfig


class PrizesConfig(AppConfig):
    name = "apps.prizes"
    label = "prizes"
    verbose_name = "Gains"

    def ready(self):
        from . import services  # noqa: F401 — enregistre les gestionnaires de validation
