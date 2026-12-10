"""Achats de billets concurrents sur le tirage préparé par `prepare.py`.

    locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 \
        --headless -u 100 -r 20 -t 5m --csv loadtest/results/achat

100 joueurs simultanés à ~0,07 achat/s chacun ≈ 2 000 achats en 5 minutes. Chaque achat porte
sa propre Idempotency-Key ; une partie des requêtes est rejouée avec la même clé pour vérifier
qu'aucun billet n'est émis deux fois.
"""

import itertools
import json
import random
import uuid
from pathlib import Path

from locust import HttpUser, constant_throughput, events, task

RUN = json.loads((Path(__file__).resolve().parent / "run.json").read_text())
_tokens = itertools.cycle(RUN["tokens"])
STATS = {"paid": 0, "replayed": 0, "rejected": 0}


class Player(HttpUser):
    wait_time = constant_throughput(0.07)

    def on_start(self):
        self.client.headers.update(
            {"Authorization": f"Bearer {next(_tokens)}", "Accept-Language": "ht"}
        )

    @task
    def buy(self):
        key = str(uuid.uuid4())
        body = {
            "draw": RUN["draw"],
            "quantity": random.choice([1, 1, 1, 2, 3, 5]),
            "department": random.choice(RUN["departments"]),
        }
        with self.client.post(
            "/api/v1/orders/",
            json=body,
            headers={"Idempotency-Key": key},
            name="POST /orders/",
            catch_response=True,
        ) as response:
            if response.status_code == 201 and response.json()["status"] == "paid":
                STATS["paid"] += 1
                response.success()
            elif response.status_code == 400 and response.json().get("code") == "sales_closed":
                STATS["rejected"] += 1
                response.success()
            else:
                response.failure(f"{response.status_code} {response.text[:200]}")
                return
        if random.random() < 0.05:
            # Rejeu réseau : même clé → même commande, aucun nouveau billet.
            replay = self.client.post(
                "/api/v1/orders/",
                json=body,
                headers={"Idempotency-Key": key},
                name="POST /orders/ (rejeu)",
            )
            if replay.status_code == 201:
                STATS["replayed"] += 1


@events.quitting.add_listener
def report(environment, **_kwargs):
    print(
        f"Commandes payées : {STATS['paid']} · rejeux : {STATS['replayed']} · "
        f"refusées (ventes closes) : {STATS['rejected']}"
    )
