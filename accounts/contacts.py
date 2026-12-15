import re

from django.core.exceptions import ValidationError


def normalize_phone(value):
    value = str(value or '').strip()
    if not re.fullmatch(r'\+?[0-9][0-9 ()-]*', value):
        raise ValidationError('Enter a phone number with 7 to 15 digits.')
    digits = re.sub(r'[^0-9]', '', value)
    if not 7 <= len(digits) <= 15:
        raise ValidationError('Enter a phone number with 7 to 15 digits.')
    return digits
