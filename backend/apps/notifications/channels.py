"""Canaux d'envoi. En démo et en tests, des adaptateurs « console » remplacent FCM et
Resend (aucun appel réel, règle 9) ; le SMS passe par le fournisseur du lot 1."""

import json
import logging

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class TransientError(Exception):
    """Échec temporaire (réseau, quota) : l'envoi sera retenté."""


class PermanentError(Exception):
    """Échec définitif (destinataire invalide) : pas de nouvel essai."""


# --- Push ------------------------------------------------------------------------------------


class PushResult:
    def __init__(self, sent: int, invalid: list[str]):
        self.sent = sent
        self.invalid = invalid


class ConsolePushSender:
    """Push simulé : messages conservés en mémoire (tests) et journalisés."""

    outbox: list[dict] = []

    def send(self, tokens, title, body, data):
        for token in tokens:
            self.outbox.append({"token": token, "title": title, "body": body, "data": data})
        logger.info("Push simulé (%s appareil(s)) : %s", len(tokens), title)
        return PushResult(len(tokens), [])


class FcmPushSender:
    """Firebase Cloud Messaging, envoi direct aux identifiants d'installation (FID)."""

    _app = None

    def _firebase(self):
        if FcmPushSender._app is None:
            import firebase_admin
            from firebase_admin import credentials

            info = json.loads(settings.FIREBASE_CREDENTIALS_JSON)
            FcmPushSender._app = firebase_admin.initialize_app(
                credentials.Certificate(info), name="lotopreneur"
            )
        return FcmPushSender._app

    def send(self, tokens, title, body, data):
        from firebase_admin import exceptions, messaging

        message = messaging.MulticastMessage(
            fids=list(tokens),
            notification=messaging.Notification(title=title, body=body),
            data={key: str(value) for key, value in data.items()},
            android=messaging.AndroidConfig(priority="high"),
        )
        try:
            response = messaging.send_each_for_multicast(message, app=self._firebase())
        except exceptions.FirebaseError as exc:
            raise TransientError(str(exc)) from exc
        invalid = [
            token
            for token, result in zip(tokens, response.responses, strict=True)
            if not result.success
            and isinstance(result.exception, messaging.UnregisteredError | ValueError)
        ]
        transient = [r for r in response.responses if not r.success and r.exception is not None]
        if response.success_count == 0 and len(transient) > len(invalid):
            raise TransientError(str(transient[0].exception))
        return PushResult(response.success_count, invalid)


def get_push_sender():
    if settings.IS_DEMO_ENVIRONMENT or not settings.FIREBASE_CREDENTIALS_JSON:
        return ConsolePushSender()
    return FcmPushSender()


# --- Email (Resend) -----------------------------------------------------------------------------


class ResendEmailBackend(BaseEmailBackend):
    """Backend Django pour l'API Resend (https://resend.com/docs/api-reference/emails)."""

    url = "https://api.resend.com/emails"
    timeout = 15

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            payload = {
                "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
                "to": list(message.to),
                "subject": message.subject,
                "text": message.body,
            }
            html = next(
                (
                    content
                    for content, mime in getattr(message, "alternatives", [])
                    if mime == "text/html"
                ),
                None,
            )
            if html:
                payload["html"] = html
            try:
                response = requests.post(
                    self.url,
                    json=payload,
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                if self.fail_silently:
                    continue
                raise TransientError("Resend injoignable.") from exc
            if response.status_code == 429 or response.status_code >= 500:
                if not self.fail_silently:
                    raise TransientError(f"Resend {response.status_code}")
                continue
            if response.status_code >= 400:
                if not self.fail_silently:
                    raise PermanentError(f"Resend {response.status_code} : {response.text[:200]}")
                continue
            sent += 1
        return sent
