"""Source d'aléa public drand (League of Entropy), réseau « quicknet » (un round toutes les 3 s).

Le round utilisé est le premier émis à l'heure du tirage ou après ; son numéro est calculable
et publié dès l'ouverture des ventes. La valeur aléatoire d'un round quicknet est le SHA-256 de
sa signature, ce que l'on vérifie ici. (La vérification BLS de la signature, plus forte, peut
être faite indépendamment avec les outils drand.)
"""

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime

import requests
from django.conf import settings


class DrandUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Beacon:
    round: int
    randomness: str
    signature: str


def round_at(moment: datetime) -> int:
    """Premier round émis à `moment` ou après."""
    elapsed = moment.timestamp() - settings.DRAND_GENESIS_TIME
    return max(1, math.ceil(elapsed / settings.DRAND_PERIOD) + 1)


def round_time(round_number: int) -> float:
    return settings.DRAND_GENESIS_TIME + (round_number - 1) * settings.DRAND_PERIOD


def fetch(round_number: int) -> Beacon:
    errors = []
    for base in settings.DRAND_URLS:
        url = f"{base.rstrip('/')}/{settings.DRAND_CHAIN_HASH}/public/{round_number}"
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{base}: {exc}")
            continue
        beacon = Beacon(int(data["round"]), data["randomness"], data["signature"])
        if beacon.round != round_number:
            errors.append(f"{base}: round inattendu {beacon.round}")
            continue
        if hashlib.sha256(bytes.fromhex(beacon.signature)).hexdigest() != beacon.randomness:
            errors.append(f"{base}: randomness ≠ SHA-256(signature)")
            continue
        return beacon
    raise DrandUnavailable("; ".join(errors) or "aucun relais drand configuré")
