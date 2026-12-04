def htmx_base_template(request):
    """
    Returns 'partial_base.html' if the request is initiated by HTMX,
    otherwise returns 'base.html' for full page reloads.
    """
    if request.headers.get('HX-Request') == 'true':
        return {'base_template': 'partial_base.html'}
    return {'base_template': 'base.html'}
