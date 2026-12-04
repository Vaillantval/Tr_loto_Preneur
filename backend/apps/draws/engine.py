"""Moteur de tirage vérifiable — bibliothèque standard uniquement (aucune dépendance Django).

Ce module est utilisé tel quel par le serveur et par `scripts/verify_draw.py`, pour que
n'importe qui puisse refaire le calcul à partir des données publiées.

Procédure :
1. À l'ouverture des ventes : graine secrète S (32 octets) ; publication de SHA-256(S).
2. À la clôture : liste canonique de chaque pool (CSV) ; publication de son SHA-256.
3. Au tirage : valeur aléatoire publique drand du round annoncé (R).
   graine finale = SHA-256(S ‖ R ‖ H), où H = SHA-256 des empreintes des pools concaténées
   dans l'ordre de traitement publié.
4. Pour chaque pool, dans l'ordre publié, le k-ième tirage vaut
   HMAC-SHA256(graine finale, « pool:k:j ») ramené à 1..N par échantillonnage de rejet
   (j = 0, 1, … jusqu'à une valeur sans biais). Un numéro déjà sorti, ou dont le joueur a déjà
   gagné (si un seul gain par joueur), est écarté et l'on passe à k + 1.
"""

import csv
import hashlib
import hmac
import io

CSV_HEADER = ["order_number", "ticket_code", "player"]
MAX_DRAWS_FACTOR = 50  # garde-fou : au plus 50 × N tirages par pool


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def commitment(secret_hex: str) -> str:
    return sha256_hex(bytes.fromhex(secret_hex))


def canonical_csv(rows) -> str:
    """rows : itérable de (numéro d'ordre, code billet, pseudonyme joueur), triés par numéro."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for order_number, code, player in rows:
        writer.writerow([int(order_number), code, player])
    return buffer.getvalue()


def parse_csv(text: str) -> list[tuple[int, str, str]]:
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if header != CSV_HEADER:
        raise ValueError("En-tête CSV inattendu.")
    return [(int(n), code, player) for n, code, player in reader]


def combined_hash(pool_hashes: list[str]) -> str:
    return sha256_hex("".join(pool_hashes))


def final_seed(secret_hex: str, randomness_hex: str, lists_hash: str) -> str:
    return sha256_hex(
        bytes.fromhex(secret_hex) + bytes.fromhex(randomness_hex) + bytes.fromhex(lists_hash)
    )


def draw_number(seed_hex: str, pool_key: str, k: int, n: int) -> int:
    """k-ième numéro (1..n) du pool, sans biais modulo."""
    if n <= 0:
        raise ValueError("Pool vide.")
    key = bytes.fromhex(seed_hex)
    limit = (2**256 // n) * n
    j = 0
    while True:
        digest = hmac.new(key, f"{pool_key}:{k}:{j}".encode(), hashlib.sha256).digest()
        value = int.from_bytes(digest, "big")
        if value < limit:
            return value % n + 1
        j += 1


def select_winners(seed_hex: str, pools, *, one_prize_per_player: bool = True) -> dict:
    """pools : liste ordonnée de dict {key, winners, players} où `players` est la liste des
    pseudonymes indexée par numéro d'ordre - 1. Retourne {key: [numéros gagnants]}."""
    results = {}
    winners_players = set()
    for pool in pools:
        key, wanted, players = pool["key"], int(pool["winners"]), pool["players"]
        n = len(players)
        chosen = []
        if n == 0 or wanted <= 0:
            results[key] = chosen
            continue
        eligible = {p for p in players if not (one_prize_per_player and p in winners_players)}
        target = min(wanted, len(eligible) if one_prize_per_player else n)
        k = 0
        while len(chosen) < target and k < MAX_DRAWS_FACTOR * n:
            number = draw_number(seed_hex, key, k, n)
            k += 1
            player = players[number - 1]
            if number in chosen or (one_prize_per_player and player in winners_players):
                continue
            chosen.append(number)
            if one_prize_per_player:
                winners_players.add(player)
        results[key] = chosen
    return results
