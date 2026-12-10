import itertools
from datetime import date

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

_phones = itertools.count(37100000)


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _private_storage(settings, tmp_path):
    """Fichiers privés (KYC…) dans un dossier temporaire pendant les tests."""
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path / "media"},
        },
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path / "private"},
        },
    }


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def superuser(django_user_model):
    return django_user_model.objects.create_superuser("50937000001", "Motdepasse!2026")


@pytest.fixture
def make_player(db):
    """Crée un joueur actif avec wallet et rôle `player`."""
    from django.contrib.auth.models import Group

    from apps.accounts.models import User
    from apps.core.models import Department
    from apps.wallet.services import get_or_create_wallet

    def factory(phone=None, password="Secret-pass-2026", **extra):
        phone = phone or f"509{next(_phones)}"
        values = {
            "first_name": "Jean",
            "last_name": "Baptiste",
            "date_of_birth": date(1990, 5, 17),
            "department": Department.objects.get(code="OUE"),
        }
        values.update(extra)
        user = User.objects.create_user(phone, password, **values)
        user.groups.add(Group.objects.get(name="player"))
        get_or_create_wallet(user)
        return user

    return factory


@pytest.fixture
def player(make_player):
    return make_player()


@pytest.fixture
def auth_client(player):
    client = APIClient()
    client.force_authenticate(player)
    return client


@pytest.fixture
def send_now(monkeypatch):
    """Exécute immédiatement les envois programmés après validation (`on_commit`)."""
    from apps.accounts.sms import ConsoleSmsProvider
    from apps.notifications.channels import ConsolePushSender

    monkeypatch.setattr("apps.notifications.services.after_commit", lambda fn: fn())
    ConsolePushSender.outbox.clear()
    ConsoleSmsProvider.sent.clear()
    return {"push": ConsolePushSender.outbox, "sms": ConsoleSmsProvider.sent}
