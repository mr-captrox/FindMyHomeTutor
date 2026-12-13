from django.shortcuts import redirect


class RoleRequiredMiddleware:
    """
    Ensures authenticated users have selected a role (GUARDIAN or TUTOR)
    before they can access the dashboard. Redirects to the role selection
    page if no role is set on the user's Profile.
    """
    EXEMPT_PREFIXES = ['/select-role/', '/accounts/', '/admin/', '/admin-panel/', '/admin-login/', '/admin-invite/', '/static/', '/healthz', '/health', '/jobs/', '/api/locations/']

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not request.user.is_superuser:
            # Active admin-panel accounts never need a tutor/guardian role.
            try:
                if request.user.admin_profile.is_active:
                    return self.get_response(request)
            except Exception:
                pass
            if not any(request.path.startswith(p) for p in self.EXEMPT_PREFIXES):
                try:
                    if not request.user.profile.role:
                        return redirect('select_role')
                except Exception:
                    pass
        return self.get_response(request)
