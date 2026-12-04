from django.apps import AppConfig


class DrawsConfig(AppConfig):
    name = "apps.draws"
    label = "draws"
    verbose_name = "Tirages"

    def ready(self):
        from . import services  # noqa: F401 — enregistre les gestionnaires de validation
