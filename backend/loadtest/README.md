# Test de charge — fin de ventes

Objectif du cahier des charges (lot 8) : **2 000 achats dans les 5 dernières minutes**, clôture
et tirage en **moins de 60 s**, registre comptable cohérent. Uniquement en environnement de démo
(`APP_ENVIRONMENT` ≠ `production`) : les scripts refusent de tourner en production.

```bash
cd backend
pip install -r loadtest/requirements.txt
python loadtest/prepare.py --players 400 --minutes 6      # joueurs crédités + tirage ouvert
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3   # autre terminal
locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 \
    --headless -u 100 -r 20 -t 5m --csv loadtest/results/achat
python loadtest/finish.py             # --fake-beacon si drand n'est pas joignable
```

`prepare.py` crée 400 joueurs (`5093999xxxx`, sans mot de passe utilisable) crédités de
5 000 HTG, un tirage départemental « au choix du joueur » et écrit les jetons JWT dans
`loadtest/run.json` (ignoré par git). `locustfile.py` achète 1 à 5 billets par requête avec une
`Idempotency-Key` et rejoue 5 % des requêtes avec la même clé. `finish.py` chronomètre la
clôture et le tirage puis vérifie : billets émis = billets payés, une commande par clé,
clôture + tirage < 60 s, `check_ledger`, chaîne d'audit, tirage publié (code de sortie ≠ 0
sinon).

Pour tester l'environnement Railway de démo, lancer `prepare.py` et `finish.py` dans le
service web (`railway run`) et pointer `--host` vers son domaine.

Résultats de la recette : voir `docs/recette.md`.
