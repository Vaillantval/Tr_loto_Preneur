from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = "Plateforme"

    def ready(self):
        from . import checks  # noqa: F401 — enregistre les contrôles de configuration
