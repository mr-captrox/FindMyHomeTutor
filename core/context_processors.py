def htmx_base_template(request):
    """
    Choose the layout shell for dashboard-style templates.

    Authenticated HTMX swaps receive only the content block, authenticated
    full-page requests receive the dashboard shell, and guests / users who
    have not selected a role receive the lightweight public shell. The public
    tuition board is intentionally reachable in all three states.
    """
    if request.headers.get('HX-Request') == 'true' and request.user.is_authenticated:
        return {'base_template': 'partial_base.html'}

    if not request.user.is_authenticated:
        return {'base_template': 'public_base.html'}

    if request.user.is_superuser:
        return {'base_template': 'base.html'}

    profile = getattr(request.user, 'profile', None)
    if not getattr(profile, 'role', ''):
        return {'base_template': 'public_base.html'}

    return {'base_template': 'base.html'}
