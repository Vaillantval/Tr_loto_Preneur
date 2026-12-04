import hashlib
from datetime import UTC, datetime

import pytest
import requests
import responses
from django.test import override_settings

from apps.draws import drand
from apps.draws.tasks import draws_tick

CHAIN = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
RELAYS = {"DRAND_URLS": ["https://r1.test", "https://r2.test"]}


def beacon_json(round_number, tamper=False):
    signature = hashlib.sha256(f"s{round_number}".encode()).hexdigest() * 3
    randomness = hashlib.sha256(bytes.fromhex(signature)).hexdigest()
    return {
        "round": round_number,
        "signature": signature,
        "randomness": "00" * 32 if tamper else randomness,
    }


def test_round_math_matches_quicknet_schedule():
    moment = datetime(2026, 12, 6, 23, 0, tzinfo=UTC)
    number = drand.round_at(moment)
    assert drand.round_time(number) >= moment.timestamp() > drand.round_time(number - 1)
    assert drand.round_at(datetime(2000, 1, 1, tzinfo=UTC)) == 1


@responses.activate
@override_settings(**RELAYS)
def test_fetch_falls_back_and_checks_randomness():
    responses.get(f"https://r1.test/{CHAIN}/public/42", body=requests.ConnectionError("down"))
    responses.get(f"https://r2.test/{CHAIN}/public/42", json=beacon_json(42))
    beacon = drand.fetch(42)
    assert beacon.round == 42 and len(beacon.randomness) == 64


@responses.activate
@override_settings(**RELAYS)
def test_fetch_rejects_tampered_or_wrong_rounds():
    responses.get(f"https://r1.test/{CHAIN}/public/7", json=beacon_json(7, tamper=True))
    responses.get(f"https://r2.test/{CHAIN}/public/7", json=beacon_json(8))
    with pytest.raises(drand.DrandUnavailable) as exc:
        drand.fetch(7)
    assert "SHA-256" in str(exc.value) and "round inattendu" in str(exc.value)
    with override_settings(DRAND_URLS=[]), pytest.raises(drand.DrandUnavailable):
        drand.fetch(7)


@pytest.mark.django_db
def test_draws_tick_task():
    assert draws_tick() == {"opened": 0, "closed": 0, "drawn": 0}
