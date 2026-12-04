"""Clients de paiement : PlopPlop (production) et simulateur (démo, tests).

Documentation : https://plopplop.solutionip.app/paiement-doc (v1.4+). Attention, le champ
`refference_id` s'écrit avec deux « f » côté PlopPlop.

Le `client_secret` ne sert qu'ici, côté serveur : signature des jetons de retrait et
vérification des webhooks.
"""

import hashlib
import hmac
import json
import logging
import time
import uuid
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

import requests
from django.conf import settings
from django.core.cache import cache
from django.urls import reverse

logger = logging.getLogger(__name__)


class GatewayError(Exception):
    """Erreur de communication ou réponse inattendue du prestataire."""

    def __init__(self, message, *, code="gateway_error", status=None, uncertain=False):
        super().__init__(message)
        self.code = code
        self.status = status
        # True quand on ne sait pas si l'opération a été exécutée (délai dépassé à l'envoi)
        self.uncertain = uncertain


@dataclass(frozen=True)
class PaymentCreated:
    transaction_id: str
    url: str | None


@dataclass(frozen=True)
class PaymentStatus:
    paid: bool
    amount: Decimal | None
    transaction_id: str
    method: str = ""
    provider_reference: str = ""


@dataclass(frozen=True)
class WithdrawalResult:
    status: str  # "success", "failed", "pending", "refunded"
    transaction_id: str = ""
    fee: Decimal | None = None
    total: Decimal | None = None
    error_code: str = ""
    message: str = ""
    raw: dict | None = None


def format_amount(amount: Decimal) -> str:
    """Forme textuelle du montant, identique dans la signature et dans le corps JSON.

    PlopPlop (PHP) recalcule la signature à partir du nombre reçu : 500.00 devient « 500 »,
    512.50 devient « 512.5 ». On envoie donc exactement cette forme minimale.
    """
    value = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return format(value.normalize(), "f")


def withdrawal_signature(amount, method, recipient, reference, timestamp, secret) -> str:
    payload = "|".join([format_amount(amount), method, recipient, reference, str(timestamp)])
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def webhook_signature(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_webhook_signature(body: bytes, header: str) -> bool:
    secret = settings.PLOPPLOP_CLIENT_SECRET
    if not secret or not header:
        return False
    return hmac.compare_digest(webhook_signature(body, secret), header.strip())


class PlopPlopGateway:
    name = "plopplop"

    def __init__(self):
        self.base_url = settings.PLOPPLOP_BASE_URL.rstrip("/") + "/"
        self.client_id = settings.PLOPPLOP_CLIENT_ID
        self.client_secret = settings.PLOPPLOP_CLIENT_SECRET
        self.timeout = settings.PLOPPLOP_TIMEOUT
        if not (self.client_id and self.client_secret):
            raise GatewayError("Identifiants PlopPlop manquants.", code="not_configured")

    # --- HTTP ---------------------------------------------------------------------------------

    def _request(self, method, path, *, json_body=None, data=None, token=None, critical=False):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = requests.request(
                method,
                self.base_url + path,
                headers=headers,
                timeout=self.timeout,
                data=data
                if data is not None
                else (json.dumps(json_body) if json_body is not None else None),
            )
        except requests.Timeout as exc:
            raise GatewayError(
                f"Délai dépassé ({path}).", code="timeout", uncertain=critical
            ) from exc
        except requests.RequestException as exc:
            raise GatewayError(f"PlopPlop injoignable ({path}).", code="unreachable") from exc
        try:
            body = response.json()
        except ValueError:
            body = {}
        logger.info("PlopPlop %s %s → %s", method, path, response.status_code)
        return response.status_code, body

    # --- Paiements ----------------------------------------------------------------------------

    def create_payment(self, reference, amount, method, *, request=None) -> PaymentCreated:
        status, body = self._request(
            "POST",
            "api/paiement-marchand",
            json_body={
                "client_id": self.client_id,
                "refference_id": reference,
                "montant": float(format_amount(amount)),
                "payment_method": method,
            },
        )
        if status != 200 or not body.get("status"):
            raise GatewayError(
                f"Création du paiement refusée ({status}) : {body.get('message')}", status=status
            )
        return PaymentCreated(
            transaction_id=str(body.get("transaction_id", "")), url=body.get("url")
        )

    def verify_payment(self, reference) -> PaymentStatus:
        status, body = self._request(
            "POST",
            "api/paiement-verify",
            json_body={"client_id": self.client_id, "refference_id": reference},
        )
        if status == 404:
            return PaymentStatus(paid=False, amount=None, transaction_id="")
        if status != 200 or not body.get("status"):
            raise GatewayError(f"Vérification impossible ({status}).", status=status)
        amount = body.get("montant")
        return PaymentStatus(
            paid=body.get("trans_status") == "ok",
            amount=Decimal(str(amount)) if amount is not None else None,
            transaction_id=str(body.get("transaction_id", "")),
            method=body.get("method", "") or "",
            provider_reference=str(body.get("provider_transac", "") or ""),
        )

    # --- Retraits marchand ----------------------------------------------------------------------

    def authenticate(self) -> str:
        status, body = self._request(
            "POST",
            "api/auth/marchand",
            json_body={"client_id": self.client_id, "client_secret": self.client_secret},
        )
        if status != 200 or not body.get("token"):
            raise GatewayError(
                f"Authentification marchand refusée ({status}).", status=status, code="auth_failed"
            )
        return body["token"]

    def withdraw(self, *, amount, method, recipient, reference) -> WithdrawalResult:
        """Étapes 1 à 3 de l'API de retrait, enchaînées immédiatement (jetons de 1 à 2 min)."""
        token = self.authenticate()
        timestamp = int(time.time())
        amount_text = format_amount(amount)
        status, body = self._request(
            "POST",
            "api/auth/marchand/withdrawal-token",
            token=token,
            json_body={
                "amount": float(amount_text),
                "method": method,
                "recipient": recipient,
                "reference": reference,
                "timestamp": timestamp,
                "withdrawal_signature": withdrawal_signature(
                    amount, method, recipient, reference, timestamp, self.client_secret
                ),
            },
        )
        if status != 200 or not body.get("withdrawal_token"):
            raise GatewayError(
                f"Jeton de retrait refusé ({status}) : {body.get('message')}",
                status=status,
                code=body.get("error_code") or "token_refused",
            )

        status, body = self._request(
            "POST",
            "api/withdraw/marchand",
            token=body["withdrawal_token"],
            critical=True,
            json_body={
                "amount": float(amount_text),
                "method": method,
                "recipient": recipient,
                "reference": reference,
            },
        )
        data = body.get("data") or {}
        if status == 200 and body.get("success"):
            return WithdrawalResult(
                status=data.get("status", "success"),
                transaction_id=str(data.get("transaction_id", "")),
                fee=Decimal(str(data["fee"])) if data.get("fee") is not None else None,
                total=Decimal(str(data["total"])) if data.get("total") is not None else None,
                raw=body,
            )
        error_code = body.get("error_code") or ""
        if status == 409:
            error_code = error_code or "DUPLICATE_REFERENCE"
        if status == 429:
            error_code = error_code or "WITHDRAWAL_COOLDOWN"
        result_status = "failed" if status == 400 and data.get("status") == "failed" else "error"
        return WithdrawalResult(
            status=result_status,
            transaction_id=str(data.get("transaction_id", "")),
            error_code=error_code,
            message=body.get("message", ""),
            raw=body,
        )

    def verify_withdrawal(self, reference) -> WithdrawalResult:
        token = self.authenticate()
        status, body = self._request(
            "POST", "api/withdraw/marchand/verify", token=token, json_body={"reference": reference}
        )
        if status == 404:
            return WithdrawalResult(status="not_found")
        if status != 200 or not body.get("success"):
            raise GatewayError(f"Vérification du retrait impossible ({status}).", status=status)
        data = body.get("data") or {}
        raw_status = data.get("status", "pending")
        normalized = {"remboursé": "refunded", "rembourse": "refunded"}.get(raw_status, raw_status)
        total = data.get("amount")
        return WithdrawalResult(
            status=normalized,
            transaction_id=str(data.get("transaction_id", "")),
            total=Decimal(str(total)) if total is not None else None,
            raw=body,
        )

    def balance(self) -> Decimal:
        token = self.authenticate()
        status, body = self._request("GET", "api/marchand/balance", token=token)
        if status != 200 or not body.get("success"):
            raise GatewayError(f"Solde marchand indisponible ({status}).", status=status)
        return Decimal(str(body["data"]["available_balance"]))


class FakeGateway:
    """Simulateur pour la démo et les tests : aucun appel réseau, aucune vraie transaction.

    - Paiement : la page de paiement simulée (/paiement/demo/<référence>/) marque le paiement
      comme réglé.
    - Retrait : réussi, sauf si le numéro destinataire se termine par 0000 (échec simulé).
    """

    name = "fake"
    FEE_RATE = Decimal("0.025")
    CACHE_PREFIX = "fakepay:"

    def create_payment(self, reference, amount, method, *, request=None) -> PaymentCreated:
        cache.set(
            self.CACHE_PREFIX + reference, {"amount": str(amount), "paid": False}, timeout=48 * 3600
        )
        url = reverse("payments:demo-checkout", args=[reference])
        if request is not None:
            url = request.build_absolute_uri(url)
        return PaymentCreated(transaction_id=f"FAKE{uuid.uuid4().hex[:12]}", url=url)

    def mark_paid(self, reference):
        state = cache.get(self.CACHE_PREFIX + reference)
        if state is not None:
            state["paid"] = True
            cache.set(self.CACHE_PREFIX + reference, state, timeout=48 * 3600)

    def verify_payment(self, reference) -> PaymentStatus:
        state = cache.get(self.CACHE_PREFIX + reference)
        if not state:
            return PaymentStatus(paid=False, amount=None, transaction_id="")
        return PaymentStatus(
            paid=state["paid"],
            amount=Decimal(state["amount"]),
            transaction_id="FAKE",
            method="moncash",
        )

    def withdraw(self, *, amount, method, recipient, reference) -> WithdrawalResult:
        if recipient.endswith("0000"):
            return WithdrawalResult(
                status="failed",
                error_code="API_TRANSFER_FAILED",
                message="Numéro refusé (simulation).",
            )
        fee = (Decimal(amount) * self.FEE_RATE).quantize(Decimal("0.01"))
        cache.set(
            self.CACHE_PREFIX + reference,
            {"status": "success", "total": str(amount + fee)},
            48 * 3600,
        )
        return WithdrawalResult(
            status="success",
            transaction_id=f"FAKEWD{uuid.uuid4().hex[:8]}",
            fee=fee,
            total=Decimal(amount) + fee,
        )

    def verify_withdrawal(self, reference) -> WithdrawalResult:
        state = cache.get(self.CACHE_PREFIX + reference)
        if not state:
            return WithdrawalResult(status="not_found")
        return WithdrawalResult(status=state["status"], total=Decimal(state["total"]))

    def balance(self) -> Decimal:
        return Decimal("1000000.00")


def get_gateway():
    if settings.IS_DEMO_ENVIRONMENT:
        return FakeGateway()
    return PlopPlopGateway()
