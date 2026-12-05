"""Prépare un test de charge : joueurs crédités, conditions acceptées et tirage ouvert.

Refuse de tourner en production. Écrit `loadtest/run.json` (tirage, départements, jetons JWT)
lu par `locustfile.py`.

    python loadtest/prepare.py --players 400 --minutes 6
"""

import argparse
import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework_simplejwt.tokens import RefreshToken  # noqa: E402

from apps.accounts.models import User  # noqa: E402
from apps.accounts.services import accept_current_terms  # noqa: E402
from apps.core.models import Department  # noqa: E402
from apps.draws import services as draws  # noqa: E402
from apps.draws.models import Draw  # noqa: E402
from apps.wallet.services import credit_deposit, get_or_create_wallet  # noqa: E402

PHONE_PREFIX = "5093999"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=400)
    parser.add_argument("--balance", default="5000", help="crédit de chaque joueur (HTG)")
    parser.add_argument("--minutes", type=int, default=6, help="durée des ventes")
    parser.add_argument("--out", default=str(HERE / "run.json"))
    args = parser.parse_args()

    if not settings.IS_DEMO_ENVIRONMENT:
        sys.exit("Refusé : le test de charge ne tourne qu'en environnement de démo.")

    group = Group.objects.get(name="player")
    departments = list(Department.objects.order_by("code").values_list("code", flat=True))
    tokens = []
    for index in range(args.players):
        phone = f"{PHONE_PREFIX}{index:04d}"
        with transaction.atomic():
            user = User.objects.filter(phone_number=phone).first()
            if user is None:
                user = User.objects.create_user(
                    phone,
                    None,
                    first_name="Charge",
                    last_name=f"Joueur {index}",
                    department=Department.objects.get(code=departments[index % len(departments)]),
                )
                user.groups.add(group)
                get_or_create_wallet(user)
                credit_deposit(user, Decimal(args.balance), f"DEP-LOAD-{phone}")
            accept_current_terms(user)
        tokens.append(str(RefreshToken.for_user(user).access_token))

    now = timezone.now()
    draw = Draw.objects.create(
        name=f"Test de charge {timezone.localtime(now):%d/%m %H:%M}",
        ticket_price=Decimal("25"),
        prize_type="percent",
        prize_percent=Decimal("50"),
        winners_count=3,
        geo_mode="departmental",
        department_choice="free",
        max_tickets_per_player=200,
        sales_open_at=now,
        sales_close_at=now + timedelta(minutes=args.minutes),
        draw_at=now + timedelta(minutes=args.minutes, seconds=30),
        status=Draw.Status.SCHEDULED,
    )
    draw = draws.open_sales(draw)
    Path(args.out).write_text(
        json.dumps(
            {"draw": str(draw.public_id), "departments": departments, "tokens": tokens},
            indent=1,
        )
    )
    print(f"Tirage {draw.public_id} ouvert jusqu'à {timezone.localtime(draw.sales_close_at)}")
    print(f"{len(tokens)} joueurs prêts → {args.out}")


if __name__ == "__main__":
    main()
