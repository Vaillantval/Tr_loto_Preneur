from django.utils import translation


class ApiLanguageMiddleware:
    """Pour /api/ : la langue suit l'en-tête Accept-Language (ht, fr, en).

    LocaleMiddleware force la langue par défaut sur les URL sans préfixe quand
    i18n_patterns(prefix_default_language=False) est utilisé ; l'app mobile envoie
    donc sa langue par en-tête, pas par préfixe d'URL.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith("/api/"):
            language = translation.get_language_from_request(request, check_path=False)
            translation.activate(language)
            request.LANGUAGE_CODE = translation.get_language()
        response = self.get_response(request)
        if request.path_info.startswith("/api/"):
            response.headers.setdefault("Content-Language", request.LANGUAGE_CODE)
        return response


class RejectNullBytesMiddleware:
    """Un octet nul dans l'URL ou ses paramètres provoquerait une erreur PostgreSQL (500) :
    la requête est refusée en amont (400)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        query = request.META.get("QUERY_STRING", "")
        if "\x00" in request.path or "%00" in query.lower() or "\x00" in query:
            from django.http import HttpResponseBadRequest

            return HttpResponseBadRequest("Requête invalide.")
        return self.get_response(request)


class ContentSecurityPolicyMiddleware:
    """Politique CSP stricte pour les pages HTML : scripts du site uniquement, aucune
    intégration dans un cadre, aucun plugin. L'API (JSON) et la documentation Swagger
    (désactivée en production) ne sont pas concernées."""

    POLICY = "; ".join(
        [
            "default-src 'self'",
            "script-src 'self'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: https:",
            "font-src 'self' data:",
            "connect-src 'self'",
            "media-src 'self' https:",
            "object-src 'none'",
            "base-uri 'self'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.get("Content-Type", "")
        if content_type.startswith("text/html") and not request.path_info.startswith("/api/"):
            response.headers.setdefault("Content-Security-Policy", self.POLICY)
        return response
