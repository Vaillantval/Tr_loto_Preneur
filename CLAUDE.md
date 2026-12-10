# LotoPreneur — instructions pour les agents de code

Plateforme de tirage en marque blanche (Transversal, Haïti) qui finance des projets
entrepreneuriaux. **Lire `docs/cahier-des-charges.md` avant toute tâche** : c'est la source de
vérité fonctionnelle. Les prompts de chaque lot sont dans `docs/phases/`.

## Structure

- `backend/` — Django 5.2 + DRF (portail web, back-office `/gestion/`, API `/api/v1/`), Celery.
- `mobile/` — application Flutter (lot 6) ; commandes et architecture dans `mobile/README.md`.
- `docs/` — cahier des charges et prompts par lot.

## Commandes (depuis `backend/`)

```bash
pip install -r requirements-dev.txt
cp .env.example .env                      # PostgreSQL + Redis locaux
python manage.py migrate
python -m pytest                          # tests (PostgreSQL requis)
ruff check . && ruff format --check .     # lint
python manage.py makemigrations --check --dry-run
python scripts/extract_messages.py       # ajoute les nouvelles chaînes aux .po
python scripts/compile_messages.py       # .po → .mo (gettext non requis)
python manage.py setup_totp 509XXXXXXXX  # TOTP d'un membre du staff (QR code)
python manage.py check_ledger            # contrôle du registre comptable
celery -A config worker -B -l info -Q default,withdrawals  # worker + beat en local
```

## Règles non négociables

1. **Argent** : `Decimal` uniquement (jamais `float`), `DecimalField(max_digits=14, decimal_places=2)`,
   montants en HTG. Tout mouvement passe par le registre en double entrée de l'app `wallet`
   (lot 1) ; aucun solde n'est un champ modifié à la main.
2. **Concurrence** : opérations financières dans `transaction.atomic()` avec
   `select_for_update()` ; traitements idempotents (référence unique, `Idempotency-Key`).
3. **Audit** : toute action d'administration sensible appelle
   `apps.audit.services.record(action, obj=..., before=..., after=..., reason=...)`.
   Le journal est chaîné et append-only : ne jamais le modifier ni le supprimer.
4. **Paramètres figés** : les règles d'un tirage sont copiées et hachées à l'ouverture des ventes ;
   jamais de modification rétroactive.
5. **Double validation** (deux admins distincts) : déclaration de gagnants, annulation de tirage,
   décaissement du Fonds, abondement.
6. **Secrets** : uniquement en variables d'environnement (`.env` jamais committé). Le
   `client_secret` PlopPlop ne quitte jamais le serveur.
7. **Fuseau** : `America/Port-au-Prince`, `USE_TZ=True` ; comparer des datetimes aware.
8. **Langues** : chaque texte visible passe par `gettext` ; champs de contenu traduits via
   django-modeltranslation (`translation.py`) ; l'API suit `Accept-Language` (ht, fr, en).
   Après ajout de chaînes : `python scripts/extract_messages.py`, traduire en ht/en au moins
   les messages vus par les joueurs (erreurs API, libellés exposés), puis
   `python scripts/compile_messages.py` et committer `.po` et `.mo`.
9. **Mode démo** : `settings.IS_DEMO_ENVIRONMENT` (variable `APP_ENVIRONMENT`) ; en démo, aucun
   appel réel à PlopPlop/Twilio, adaptateurs simulés.
10. **Erreurs API** : format `{code, message, details}` (`apps/core/api/exceptions.py`). Les
    erreurs métier lèvent `apps.core.exceptions.BusinessError(code, message, status)` (ou une
    sous-classe), converties automatiquement.
11. **Wallet** : n'utiliser que `apps.wallet.services` (`credit_deposit`, `debit_purchase`,
    `lock_for_withdrawal`, `release_lock`, `settle_withdrawal`, `credit_prize`, `refund`,
    `post_entry`). Chaque opération a une référence unique (`DEP-…`, `ORD-…`, `WD-…`) qui la rend
    idempotente.
12. **Paiements** : uniquement via `apps.payments.services` et `get_gateway()` (PlopPlop en
    production, `FakeGateway` en démo et en tests). Un dépôt n'est crédité qu'après
    `paiement-verify`. Les retraits passent par la file `withdrawals` (un envoi toutes les
    125 s minimum) ; un retrait au résultat incertain n'est jamais renvoyé sans vérification.
    Les endpoints qui créent de l'argent ou des billets utilisent `@idempotent`
    (`apps/core/api/idempotency.py`).
13. **Tirages** : transitions uniquement via `apps.draws.services` (jamais en changeant
    `status` à la main). `apps/draws/engine.py` ne dépend que de la bibliothèque standard et
    son vecteur de test figé (`test_frozen_vector`) ne doit jamais changer : un tirage publié
    doit rester vérifiable par `scripts/verify_draw.py`.
14. **Double validation** : `apps.audit.approvals` (`@register(action, on_reject=...)`,
    `request_approval`, `approve`, `reject`) ; le valideur doit être un autre administrateur.
    `on_reject` remet l'objet dans son état initial si la demande est rejetée ou échoue.
15. **Fonds** : un décaissement ne sort que via `apps.payments.services.create_payout_withdrawal`
    (bloque le sous-compte `fund:<dep>` sur `payouts_locked`, puis file `withdrawals`) après
    validation « fund.disburse » ; les contributions de sponsors passent par
    `apps.sponsors.services.record_contribution` (banque → Fonds) ; l'impact public ne contient
    que des agrégats, jamais de donnée personnelle.

16. **App mobile** : Material via `package:material_ui/material_ui.dart` (Flutter ≥ 3.47) ;
    montants avec `Money` (centimes entiers) ; textes dans `lib/l10n/app_{fr,ht,en}.arb` puis
    `flutter gen-l10n` ; une `Idempotency-Key` par intention du joueur.
17. **Notifications** : un service métier signale un événement avec
    `apps.notifications.services.notify(event, user, context)` (événements dans
    `notifications/events.py`, gabarits ht/fr/en en base) ; textes calculés passés en
    `Text(gettext_noop("…"))` pour être rendus dans la langue du joueur ; annonces de masse via
    `after_commit` + tâche Celery. Incidents d'exploitation : `apps.ops.alerts.raise_alert`.

## Conventions

- Une app = `apps/<nom>/` avec `models.py`, `services.py` (logique métier, appelée par les vues et
  les tâches), `api/` (serializers, views, urls), `tasks.py`, `admin.py`, `tests/`.
- Routes API ajoutées dans `config/api_urls.py` via `include("apps.<nom>.api.urls")`.
- Logique métier dans `services.py`, jamais dans les vues, serializers ou signaux.
- Tests pytest à côté du code (fixtures `player`, `make_player`, `auth_client`, `superuser` dans
  `conftest.py`) ; tests transactionnels avec `serialized_rollback=True` ; couverture ≥ 85 % (CI) et ≥ 95 % visée sur wallet, payments,
  draws, prizes, accounting. Les appels HTTP externes sont simulés dans les tests.
- Fichiers déposés : toujours un validateur de `apps.core.uploads` (`validate_document`,
  `validate_image`, `validate_video` : extension **et** signature du contenu), y compris dans les
  serializers DRF (le validateur du modèle n'y est pas appelé) ; documents sensibles dans le
  stockage `private` (bucket `R2_PRIVATE_BUCKET_NAME`, jamais public).
- Stockage : volume Railway par défaut (`DATA_DIR` / `RAILWAY_VOLUME_MOUNT_PATH`) porté par le
  service `web` (`APP_PROCESSES=web+files`) ; `worker`, `withdrawals`, `beat` sans volume
  (`FILE_STORAGE=none`). **Toute tâche Celery qui lit ou écrit un fichier va sur la file
  `files`** (`CELERY_TASK_ROUTES`) ; documents privés servis par `apps.core.media` sur lien
  signé (`apps.core.storage`) ; R2 en option.
- Versions de l'app : `apps.releases` ; lien unique `/app/` (jamais d'URL d'APK en dur ailleurs).
- Pas de JavaScript en ligne (CSP `script-src 'self'`) : fichiers dans `static/js/`.
- Recette, charge et mise en production : `docs/recette.md`, `backend/loadtest/`,
  `docs/mise-en-production.md`, `docs/guide-administrateur.md`.
- Ruff (ligne 100). Noms de code en anglais, textes utilisateur et commentaires en français.
- Une migration de données pour tout référentiel ; jamais de modification d'une migration publiée.
- Commits et PR en français, petits et thématiques ; une branche par lot (`lot-N-<sujet>`),
  PR vers `develop`.
