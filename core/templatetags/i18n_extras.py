"""Template helpers for the Bangla/English switch.

Django's bundled ``bn`` number formats keep Latin digits, so the site renders
Bengali digits in Bangla mode through the ``bengali_digits`` filter (a no-op
in English mode). Display-only; form values and stored data are untouched.
"""
from django import template
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import get_language

register = template.Library()

_BN_DIGITS = str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯')


@register.filter
def format_duration(value):
    """Render a timedelta/seconds value as a short localized duration.

    Accepts a ``timedelta``, a number of seconds, or ``None``. Numbers stay
    Latin here; templates pipe the result through ``bengali_digits`` when
    Bangla numerals are wanted.
    """
    if value is None:
        return ''
    try:
        total_seconds = int(value.total_seconds()) if hasattr(value, 'total_seconds') else int(value)
    except (TypeError, ValueError):
        return str(value)
    if total_seconds < 60:
        text = _('<1 min') if total_seconds < 30 else _('1 min')
        return text
    total_minutes = total_seconds // 60
    if total_minutes < 60:
        return _('%(minutes)d min') % {'minutes': total_minutes}
    hours, minutes = divmod(total_minutes, 60)
    if minutes:
        return _('%(hours)d h %(minutes)d min') % {'hours': hours, 'minutes': minutes}
    return _('%(hours)d h') % {'hours': hours}


@register.filter
def short_timesince(value):
    """Return a compact relative age suitable for dense activity rows."""
    if value is None:
        return ''
    try:
        seconds = max(0, int((timezone.now() - value).total_seconds()))
    except (TypeError, ValueError):
        return ''
    if seconds < 60:
        return _('now')
    if seconds < 3600:
        count, message = seconds // 60, _('%(count)d min ago')
    elif seconds < 86400:
        count, message = seconds // 3600, _('%(count)d h ago')
    else:
        count, message = seconds // 86400, _('%(count)d d ago')
    return message % {'count': count}


@register.filter
def bengali_digits(value):
    """Convert Latin digits to Bengali digits when the active language is Bangla."""
    if value is None:
        return value
    language = (get_language() or '').lower()
    if language.startswith('bn'):
        return str(value).translate(_BN_DIGITS)
    return value
