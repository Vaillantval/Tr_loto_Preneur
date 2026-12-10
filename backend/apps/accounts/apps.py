from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Comptes"

    def ready(self):
        from django.contrib import admin

        from .admin_site import LotoAdminSite

        # Remplace le site d'admin par défaut par la version avec TOTP (cf. django-otp).
        admin.site.__class__ = LotoAdminSite
