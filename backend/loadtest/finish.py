"""Clôture et tire le tirage du test de charge, en chronométrant chaque étape, puis contrôle
la cohérence : billets émis = billets payés, aucun doublon d'idempotence, registre équilibré,
journal d'audit intact.

    python loadtest/finish.py            # attend l'heure de clôture puis le round drand
    python loadtest/finish.py --fake-beacon   # démo hors ligne : round drand simulé
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db.models import Count, Sum  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.audit.services import verify_chain  # noqa: E402
from apps.core.models import IdempotencyKey  # noqa: E402
from apps.draws import drand  # noqa: E402
from apps.draws import services as draws  # noqa: E402
from apps.draws.models import Draw, Order, Ticket  # noqa: E402
from apps.wallet.services import check_ledger  # noqa: E402


def fake_beacon(round_number):
    signature = hashlib.sha256(f"charge-{round_number}".encode()).hexdigest() * 3
    randomness = hashlib.sha256(bytes.fromhex(signature)).hexdigest()
    return drand.Beacon(round_number, randomness, signature)


def step(label, func):
    start = time.perf_counter()
    result = func()
    elapsed = time.perf_counter() - start
    print(f"{label:<28} {elapsed:6.2f} s")
    return result, elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fake-beacon", action="store_true")
    args = parser.parse_args()
    if not settings.IS_DEMO_ENVIRONMENT:
        sys.exit("Refusé : le test de charge ne tourne qu'en environnement de démo.")

    run = json.loads((HERE / "run.json").read_text())
    draw = Draw.objects.get(public_id=run["draw"])
    while timezone.now() < draw.sales_close_at:
        time.sleep(1)

    paid = Order.objects.filter(draw=draw, status=Order.Status.PAID)
    totals = paid.aggregate(orders=Count("id"), tickets=Sum("quantity"), amount=Sum("amount"))
    print(
        f"Commandes payées : {totals['orders']} · billets : {totals['tickets']} · "
        f"ventes : {totals['amount']} HTG"
    )

    draw, close_time = step("Clôture des ventes", lambda: draws.close_sales(draw))
    while timezone.now() < draw.draw_at or time.time() < drand.round_time(draw.drand_round):
        time.sleep(1)
    patch = (
        mock.patch.object(drand, "fetch", side_effect=fake_beacon)
        if args.fake_beacon
        else mock.patch.object(drand, "fetch", wraps=drand.fetch)
    )
    with patch:
        draw, draw_time = step("Tirage et crédit des gains", lambda: draws.run_online_draw(draw))
    print(f"Statut : {draw.status} · gagnants : {json.dumps(draw.result.winners)[:300]}")

    checks = {
        "billets émis = billets payés": Ticket.objects.filter(draw=draw).count()
        == (totals["tickets"] or 0),
        "une commande par clé d'idempotence": Order.objects.filter(draw=draw).count()
        == IdempotencyKey.objects.filter(
            endpoint="/api/v1/orders/", status_code=201, created_at__gte=draw.sales_open_at
        ).count(),
        "clôture + tirage < 60 s": close_time + draw_time < 60,
        "registre équilibré": not check_ledger(),
        "journal d'audit intact": verify_chain()[0],
        "tirage publié": draw.status == Draw.Status.PUBLISHED,
    }
    for label, ok in checks.items():
        print(f"{'OK ' if ok else 'ÉCHEC'} {label}")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
