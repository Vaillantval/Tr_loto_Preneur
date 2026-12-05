"""Catalogue des événements notifiés aux joueurs.

Pour chaque événement : canaux par défaut et caractère « critique ». Un événement critique
(gain, annulation, retrait échoué…) est envoyé sur tous ses canaux quelles que soient les
préférences du joueur : il concerne son argent. Les autres respectent les préférences.
"""

from dataclasses import dataclass

PUSH, EMAIL, SMS, IN_APP = "push", "email", "sms", "in_app"
CHANNELS = (PUSH, EMAIL, SMS, IN_APP)


@dataclass(frozen=True)
class Event:
    code: str
    channels: tuple[str, ...]
    critical: bool = False


EVENTS = {
    e.code: e
    for e in [
        Event("deposit.confirmed", (PUSH, IN_APP)),
        Event("order.paid", (IN_APP, EMAIL)),
        Event("draw.results", (PUSH, IN_APP)),
        Event("draw.decision", (PUSH, IN_APP, EMAIL)),
        Event("draw.cancelled", (PUSH, IN_APP, EMAIL, SMS), critical=True),
        Event("prize.won", (PUSH, IN_APP, EMAIL, SMS), critical=True),
        Event("prize.cheque_ready", (PUSH, IN_APP, SMS), critical=True),
        Event("withdrawal.succeeded", (PUSH, IN_APP)),
        Event("withdrawal.failed", (PUSH, IN_APP, SMS), critical=True),
        Event("fund.application_submitted", (IN_APP, EMAIL)),
        Event("fund.application_selected", (PUSH, IN_APP, EMAIL)),
        Event("fund.application_rejected", (IN_APP, EMAIL)),
        Event("fund.disbursement_paid", (PUSH, IN_APP, EMAIL, SMS), critical=True),
        Event("admin.alert", (EMAIL, PUSH, IN_APP), critical=True),
    ]
}


def event_choices():
    return [(code, code) for code in EVENTS]
