from .context import current_request


class AuditRequestMiddleware:
    """Expose la requête courante au service d'audit (IP, navigateur, acteur)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            current_request.reset(token)
