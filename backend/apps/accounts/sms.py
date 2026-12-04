"""Fournisseurs d'OTP par SMS, interchangeables.

- `ConsoleSmsProvider` : démo et tests ; le code est toujours 000000 et n'est envoyé nulle part.
- `TwilioVerifyProvider` : Twilio Verify (le code est généré et vérifié par Twilio).

En environnement démo, le fournisseur console est imposé quoi qu'indique `SMS_PROVIDER`.
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

DEMO_CODE = "000000"


class SmsProviderError(Exception):
    pass


class SmsProvider:
    name = "base"

    def send(self, phone_number: str, purpose: str, language: str = "fr") -> str:
        """Envoie un code ; retourne une référence fournisseur."""
        raise NotImplementedError

    def check(self, phone_number: str, code: str, provider_ref: str = "") -> bool:
        raise NotImplementedError


class ConsoleSmsProvider(SmsProvider):
    name = "console"

    def send(self, phone_number, purpose, language="fr"):
        logger.info(
            "OTP (%s) pour %s••••%s : %s", purpose, phone_number[:5], phone_number[-2:], DEMO_CODE
        )
        return "console"

    def check(self, phone_number, code, provider_ref=""):
        return code == DEMO_CODE


class TwilioVerifyProvider(SmsProvider):
    name = "twilio"
    base_url = "https://verify.twilio.com/v2/Services"
    timeout = 15

    def __init__(self):
        self.sid = settings.TWILIO_ACCOUNT_SID
        self.token = settings.TWILIO_AUTH_TOKEN
        self.service = settings.TWILIO_VERIFY_SERVICE_SID
        if not (self.sid and self.token and self.service):
            raise SmsProviderError("Configuration Twilio incomplète.")

    def _post(self, path, data):
        try:
            response = requests.post(
                f"{self.base_url}/{self.service}/{path}",
                data=data,
                auth=(self.sid, self.token),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise SmsProviderError("Twilio injoignable.") from exc
        if response.status_code >= 500:
            raise SmsProviderError(f"Erreur Twilio {response.status_code}.")
        return response

    def send(self, phone_number, purpose, language="fr"):
        # Twilio Verify ne propose pas le kreyòl : le français est utilisé dans ce cas.
        locale = "en" if language == "en" else "fr"
        response = self._post(
            "Verifications", {"To": f"+{phone_number}", "Channel": "sms", "Locale": locale}
        )
        if response.status_code >= 400:
            raise SmsProviderError(f"Envoi refusé par Twilio ({response.status_code}).")
        return response.json().get("sid", "")

    def check(self, phone_number, code, provider_ref=""):
        response = self._post("VerificationCheck", {"To": f"+{phone_number}", "Code": code})
        if response.status_code == 404:  # vérification expirée ou déjà utilisée
            return False
        if response.status_code >= 400:
            raise SmsProviderError(f"Vérification refusée par Twilio ({response.status_code}).")
        return response.json().get("status") == "approved"


def get_sms_provider() -> SmsProvider:
    if settings.IS_DEMO_ENVIRONMENT or settings.SMS_PROVIDER == "console":
        return ConsoleSmsProvider()
    if settings.SMS_PROVIDER == "twilio":
        return TwilioVerifyProvider()
    raise SmsProviderError(f"Fournisseur SMS inconnu : {settings.SMS_PROVIDER}")
