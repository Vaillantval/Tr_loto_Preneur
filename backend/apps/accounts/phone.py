"""Normalisation des numéros haïtiens au format 509XXXXXXXX (format attendu par PlopPlop)."""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

_DIGITS = re.compile(r"\D+")


def normalize_phone(value: str) -> str:
    """Retourne le numéro au format 509XXXXXXXX ou lève ValidationError."""
    digits = _DIGITS.sub("", value or "")
    if len(digits) == 8:
        digits = "509" + digits
    if len(digits) != 11 or not digits.startswith("509"):
        raise ValidationError(
            _("Numéro de téléphone haïtien invalide (format 509XXXXXXXX)."), code="invalid_phone"
        )
    return digits
