"""Le moteur est déterministe : ces vecteurs figés garantissent qu'un changement de code ne
modifie jamais silencieusement le résultat d'un tirage déjà publié."""

import collections

import pytest

from apps.draws import engine

SECRET = "11" * 32
RANDOMNESS = "22" * 32


def test_commitment_and_seed_are_stable():
    assert engine.commitment(SECRET) == engine.sha256_hex(bytes.fromhex(SECRET))
    lists = engine.combined_hash(["aa" * 32, "bb" * 32])
    seed = engine.final_seed(SECRET, RANDOMNESS, lists)
    assert seed == engine.sha256_hex(bytes.fromhex(SECRET + RANDOMNESS + lists))
    assert len(seed) == 64


def test_canonical_csv_roundtrip():
    rows = [(1, "LP-A", "p1"), (2, "LP-B", "p2")]
    text = engine.canonical_csv(rows)
    assert text == "order_number,ticket_code,player\n1,LP-A,p1\n2,LP-B,p2\n"
    assert engine.parse_csv(text) == rows
    with pytest.raises(ValueError):
        engine.parse_csv("x,y,z\n")


def test_draw_number_is_deterministic_and_in_range():
    seed = "ab" * 32
    numbers = [engine.draw_number(seed, "OUE", k, 7) for k in range(20)]
    assert numbers == [engine.draw_number(seed, "OUE", k, 7) for k in range(20)]
    assert all(1 <= n <= 7 for n in numbers)
    assert numbers != [engine.draw_number(seed, "NRD", k, 7) for k in range(20)]
    with pytest.raises(ValueError):
        engine.draw_number(seed, "OUE", 0, 0)


def test_draw_number_has_no_visible_bias():
    seed = "cd" * 32
    counts = collections.Counter(engine.draw_number(seed, "X", k, 6) for k in range(12000))
    expected = 12000 / 6
    chi2 = sum((c - expected) ** 2 / expected for c in counts.values())
    assert len(counts) == 6
    assert chi2 < 20.5  # seuil 0,1 % pour 5 degrés de liberté


def test_select_winners_excludes_repeat_players_across_pools():
    seed = "ef" * 32
    pools = [
        {"key": "OUE", "winners": 2, "players": ["alice", "bob", "alice", "carl"]},
        {"key": "NRD", "winners": 2, "players": ["alice", "bob"]},
        {"key": "SUD", "winners": 1, "players": []},
    ]
    winners = engine.select_winners(seed, pools)
    oue_players = {pools[0]["players"][n - 1] for n in winners["OUE"]}
    nrd_players = {pools[1]["players"][n - 1] for n in winners["NRD"]}
    assert len(winners["OUE"]) == 2 and len(oue_players) == 2
    assert not oue_players & nrd_players
    assert len(winners["NRD"]) == 2 - len(oue_players & {"alice", "bob"})
    assert winners["SUD"] == []
    assert winners == engine.select_winners(seed, pools)


def test_select_winners_allows_repeats_when_configured():
    pools = [{"key": "NATIONAL", "winners": 3, "players": ["solo", "solo", "solo"]}]
    assert len(engine.select_winners("01" * 32, pools, one_prize_per_player=False)["NATIONAL"]) == 3
    assert len(engine.select_winners("01" * 32, pools)["NATIONAL"]) == 1


def test_frozen_vector():
    """Vecteur de référence : toute modification du moteur doit le laisser intact."""
    pools = [{"key": "OUE", "winners": 3, "players": [f"p{i}" for i in range(100)]}]
    assert engine.select_winners("00" * 32, pools) == {"OUE": FROZEN_OUE}


FROZEN_OUE = [51, 89, 37]
