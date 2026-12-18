def _admin_panel_profile(request):
    """Return the active AdminProfile for the request user, or None."""
    user = getattr(request, 'user', None)
    if user is None or not getattr(user, 'is_authenticated', False):
        return None
    try:
        profile = user.admin_profile
    except Exception:
        return None
    return profile if profile.is_active else None


def mobile_nav_context(request):
    """Unread chat-notification count for the role-aware mobile navigation."""
    user = getattr(request, 'user', None)
    if (
        user is None
        or not getattr(user, 'is_authenticated', False)
        or request.headers.get('HX-Request') == 'true'
        or request.path.startswith('/admin-panel/')
        or request.path == '/dashboard/'
    ):
        return {'unread_message_count': 0}
    from .models import Notification
    return {
        'unread_message_count': Notification.objects.filter(
            recipient=user, kind='MESSAGE', is_read=False
        ).count(),
    }


def htmx_base_template(request):
    """
    Choose the layout shell for dashboard-style templates.

    Authenticated HTMX swaps receive only the content block, authenticated
    full-page requests receive the dashboard shell, and guests / users who
    have not selected a role receive the lightweight public shell. The public
    tuition board is intentionally reachable in all three states.
    """
    admin_panel_profile = _admin_panel_profile(request)

    # Admin panel pages use their own dedicated shell (no tutor/guardian
    # sidebar/topbar, so dual-role accounts never see two nav lists), and
    # only the content fragment when loaded via HTMX so a full HTML document
    # is never swapped inside #dashboard-content.
    if request.path.startswith('/admin-panel/'):
        if request.headers.get('HX-Request') == 'true' and request.user.is_authenticated:
            return {'base_template': 'partial_base.html', 'admin_panel_profile': admin_panel_profile}
        return {'base_template': 'admin_panel/shell_base.html', 'admin_panel_profile': admin_panel_profile}

    if request.headers.get('HX-Request') == 'true' and request.user.is_authenticated:
        return {'base_template': 'partial_base.html', 'admin_panel_profile': admin_panel_profile}

    if not request.user.is_authenticated:
        return {'base_template': 'public_base.html', 'admin_panel_profile': None}

    if request.user.is_superuser or admin_panel_profile is not None:
        return {'base_template': 'base.html', 'admin_panel_profile': admin_panel_profile}

    profile = getattr(request.user, 'profile', None)
    if not getattr(profile, 'role', ''):
        return {'base_template': 'public_base.html', 'admin_panel_profile': admin_panel_profile}

    return {'base_template': 'base.html', 'admin_panel_profile': admin_panel_profile}
