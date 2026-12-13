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


def htmx_base_template(request):
    """
    Choose the layout shell for dashboard-style templates.

    Authenticated HTMX swaps receive only the content block, authenticated
    full-page requests receive the dashboard shell, and guests / users who
    have not selected a role receive the lightweight public shell. The public
    tuition board is intentionally reachable in all three states.
    """
    admin_panel_profile = _admin_panel_profile(request)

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
