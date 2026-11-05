"""Normalization and check-digit validation for Brazilian CNPJs."""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

INVALID_CNPJ_MESSAGE = _('Informe um CNPJ válido.')


def normalize_cnpj(value):
    """Return a CNPJ without punctuation, uppercase, for stable uniqueness."""

    value = (value or '').strip().upper()
    return re.sub(r'[.\-/\s]', '', value)


def validate_cnpj(value):
    """Validate both numeric and alphanumeric Brazilian CNPJ check digits."""

    cnpj = normalize_cnpj(value)
    if len(cnpj) != 14 or not cnpj[:12].isalnum() or not cnpj[-2:].isdigit():
        raise ValidationError(INVALID_CNPJ_MESSAGE, code='invalid_cnpj')
    if len(set(cnpj[:12])) == 1:
        raise ValidationError(INVALID_CNPJ_MESSAGE, code='invalid_cnpj')

    values = [ord(character) - 48 for character in cnpj]
    # CNPJ check digits use two weighted modulo-11 sums over the identifier.
    first_weights = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    second_weights = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)

    first_digit = sum(
        value * weight for value, weight in zip(values[:12], first_weights)
    )
    first_digit = 0 if first_digit % 11 < 2 else 11 - first_digit % 11
    second_digit = sum(
        value * weight
        for value, weight in zip(values[:12] + [first_digit], second_weights)
    )
    second_digit = 0 if second_digit % 11 < 2 else 11 - second_digit % 11

    if values[-2:] != [first_digit, second_digit]:
        raise ValidationError(INVALID_CNPJ_MESSAGE, code='invalid_cnpj')
