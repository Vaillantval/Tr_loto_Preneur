class BusinessError(Exception):
    """Erreur métier : code stable + message traduit, convertie en réponse API par
    `apps.core.api.exceptions.exception_handler`."""

    status = 400

    def __init__(self, code, message, status=None, details=None):
        super().__init__(str(message))
        self.code = code
        self.message = message
        self.details = details
        if status is not None:
            self.status = status
