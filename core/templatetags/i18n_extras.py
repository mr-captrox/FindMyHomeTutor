"""Template helpers for the Bangla/English switch.

Django's bundled ``bn`` number formats keep Latin digits, so the site renders
Bengali digits in Bangla mode through the ``bengali_digits`` filter (a no-op
in English mode). Display-only; form values and stored data are untouched.
"""
from django import template
from django.utils.translation import get_language

register = template.Library()

_BN_DIGITS = str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯')


@register.filter
def bengali_digits(value):
    """Convert Latin digits to Bengali digits when the active language is Bangla."""
    if value is None:
        return value
    language = (get_language() or '').lower()
    if language.startswith('bn'):
        return str(value).translate(_BN_DIGITS)
    return value
