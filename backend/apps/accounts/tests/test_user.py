import pytest
from django.core.exceptions import ValidationError

from apps.accounts.phone import normalize_phone

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("50937123456", "50937123456"),
        ("+509 3712-3456", "50937123456"),
        ("37123456", "50937123456"),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["", "123", "15551234567", "5093712345"])
def test_normalize_phone_rejects_invalid(raw):
    with pytest.raises(ValidationError):
        normalize_phone(raw)


def test_create_user_normalizes_phone(django_user_model):
    user = django_user_model.objects.create_user("+509 3712 3456", "secret-pass")
    assert user.phone_number == "50937123456"
    assert user.check_password("secret-pass")
    assert not user.is_staff
    assert user.masked_phone == "50937••••56"


def test_create_superuser(superuser):
    assert superuser.is_staff and superuser.is_superuser
