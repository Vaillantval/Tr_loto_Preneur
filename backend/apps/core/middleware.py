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
