"""Données de démonstration pour la recette (jamais en production).

    python manage.py seed_demo --admin-password '…' [--players 20] [--player-password '…']

Crée deux administrateurs (la double validation exige deux personnes), des joueurs crédités
répartis dans les départements, un tirage en ligne et un tirage physique ouverts avec quelques
billets vendus. Relancer la commande complète les données sans les dupliquer.
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import accept_current_terms
from apps.core.exceptions import BusinessError
from apps.core.models import Department
from apps.draws import services as draws
from apps.draws.models import Draw
from apps.wallet.services import credit_deposit, get_or_create_wallet

ADMIN_PHONES = ("50930000001", "50930000002")
PLAYER_PREFIX = "5093100"
ONLINE_NAME = "Démo — tirage en ligne"
PHYSICAL_NAME = "Démo — tirage physique"


class Command(BaseCommand):
    help = "Crée des données de démonstration (environnement de démo uniquement)."

    def add_arguments(self, parser):
        parser.add_argument("--admin-password", required=True)
        parser.add_argument("--player-password", default=None)
        parser.add_argument("--players", type=int, default=20)
        parser.add_argument("--balance", default="2000")

    def handle(self, *args, **options):
        if not settings.IS_DEMO_ENVIRONMENT:
            raise CommandError("Refusé : seed_demo ne tourne qu'en environnement de démo.")
        admins = [
            self._admin(phone, options["admin_password"], index)
            for index, phone in enumerate(ADMIN_PHONES)
        ]
        players = self._players(options)
        online = self._draw(
            ONLINE_NAME,
            draw_mode="online",
            geo_mode="departmental",
            prize_type="percent",
            prize_percent=Decimal("50"),
            winners_count=1,
        )
        physical = self._draw(
            PHYSICAL_NAME,
            draw_mode="physical",
            geo_mode="national",
            prize_type="fixed",
            prize_amount=Decimal("10000"),
            winners_count=3,
            location="Port-au-Prince",
            witnesses="Me X, huissier",
        )
        sold = self._sell(players, [online, physical])
        self.stdout.write(
            self.style.SUCCESS(
                f"Administrateurs : {', '.join(a.phone_number for a in admins)} · "
                f"joueurs : {len(players)} · billets vendus : {sold}\n"
                f"Tirages : {online.public_id} (en ligne), {physical.public_id} (physique)\n"
                "Activez le TOTP des administrateurs : python manage.py setup_totp <téléphone>"
            )
        )

    def _admin(self, phone, password, index):
        user = User.objects.filter(phone_number=phone).first()
        if user is None:
            user = User.objects.create_user(
                phone,
                password,
                first_name="Admin",
                last_name=f"Démo {index + 1}",
                is_staff=True,
                is_superuser=index == 0,
            )
            user.groups.add(Group.objects.get(name="superadmin" if index == 0 else "admin"))
        return user

    def _players(self, options):
        group = Group.objects.get(name="player")
        departments = list(Department.objects.order_by("code"))
        players = []
        for index in range(options["players"]):
            phone = f"{PLAYER_PREFIX}{index:04d}"
            with transaction.atomic():
                user = User.objects.filter(phone_number=phone).first()
                if user is None:
                    user = User.objects.create_user(
                        phone,
                        options["player_password"],
                        first_name="Joueur",
                        last_name=f"Démo {index + 1}",
                        department=departments[index % len(departments)],
                    )
                    user.groups.add(group)
                    get_or_create_wallet(user)
                    credit_deposit(user, Decimal(options["balance"]), f"DEP-DEMO-{phone}")
                accept_current_terms(user)
            players.append(user)
        return players

    def _draw(self, name, **config):
        draw = Draw.objects.filter(name=name, status=Draw.Status.OPEN).first()
        if draw:
            return draw
        now = timezone.now()
        draw = Draw.objects.create(
            name=name,
            ticket_price=Decimal("25"),
            sales_open_at=now,
            sales_close_at=now + timedelta(days=2),
            draw_at=now + timedelta(days=2, minutes=30),
            status=Draw.Status.SCHEDULED,
            **config,
        )
        return draws.open_sales(draw)

    def _sell(self, players, open_draws):
        rng = random.Random(2026)  # noqa: S311 — données de démo reproductibles
        sold = 0
        for draw in open_draws:
            if draw.orders.exists():
                continue
            for user in players:
                quantity = rng.randint(1, 3)
                try:
                    order, _deposit = draws.purchase(user, draw, quantity)
                except BusinessError as exc:
                    self.stderr.write(f"{user.phone_number} : {exc}")
                    continue
                sold += order.quantity if order.status == "paid" else 0
        return sold
