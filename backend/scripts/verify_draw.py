#!/usr/bin/env python3
"""Vérification indépendante d'un tirage en ligne LotoPreneur.

N'importe qui peut refaire le calcul à partir des données publiées, sans faire confiance à
l'opérateur :

    python verify_draw.py https://<site>/api/v1/draws/<id>/proof/
    python verify_draw.py preuve.json            # fichier téléchargé

Le script vérifie, dans l'ordre :
1. que la graine secrète révélée correspond à l'engagement publié à l'ouverture des ventes ;
2. que chaque liste de billets correspond à l'empreinte publiée à la clôture ;
3. que la valeur drand est bien SHA-256(signature) (et, avec --drand, qu'elle est identique à
   celle servie par les relais drand publics) ;
4. que la graine finale et les numéros gagnants recalculés sont ceux publiés.

Dépendances : bibliothèque standard Python 3.10+ uniquement.
"""

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from apps.draws import engine  # noqa: E402 — module sans dépendance Django

DRAND_RELAY = "https://api.drand.sh"


def load(source: str) -> dict:
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=30) as response:  # noqa: S310
            return json.load(response)
    return json.loads(Path(source).read_text(encoding="utf-8"))


def verify(proof: dict, check_drand: bool = False) -> list[str]:
    errors = []
    secret = proof["seed_secret"]
    if engine.commitment(secret) != proof["seed_commitment"]:
        errors.append("La graine révélée ne correspond pas à l'engagement publié.")

    pools = []
    for pool in proof["pools"]:
        if engine.sha256_hex(pool["csv"]) != pool["sha256"]:
            errors.append(f"Liste du pool {pool['key']} : empreinte différente.")
        rows = engine.parse_csv(pool["csv"])
        pools.append(
            {
                "key": pool["key"],
                "winners": pool["winners_count"],
                "players": [player for _n, _code, player in rows],
            }
        )

    drand_data = proof["drand"]
    signature, randomness = drand_data["signature"], drand_data["randomness"]
    if hashlib.sha256(bytes.fromhex(signature)).hexdigest() != randomness:
        errors.append("La valeur drand n'est pas SHA-256(signature).")
    if check_drand:
        url = f"{DRAND_RELAY}/{drand_data['chain_hash']}/public/{drand_data['round']}"
        with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310
            public = json.load(response)
        if public["randomness"] != randomness:
            errors.append("La valeur drand publiée diffère de celle des relais publics.")

    lists_hash = engine.combined_hash([p["sha256"] for p in proof["pools"]])
    if lists_hash != proof["lists_hash"]:
        errors.append("Empreinte combinée des listes différente.")
    seed = engine.final_seed(secret, randomness, lists_hash)
    if seed != proof["final_seed"]:
        errors.append("Graine finale différente.")
    winners = engine.select_winners(seed, pools, one_prize_per_player=proof["one_prize_per_player"])
    published = {k: list(v) for k, v in proof["winners"].items()}
    if winners != published:
        errors.append(f"Gagnants différents : recalculés {winners}, publiés {published}.")
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="URL ou fichier JSON de la preuve du tirage")
    parser.add_argument(
        "--drand", action="store_true", help="comparer aussi la valeur drand avec un relais public"
    )
    args = parser.parse_args(argv)
    errors = verify(load(args.source), check_drand=args.drand)
    if errors:
        for error in errors:
            print(f"ÉCHEC : {error}")
        return 1
    print("Tirage vérifié : la graine, les listes et les gagnants publiés sont cohérents.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
