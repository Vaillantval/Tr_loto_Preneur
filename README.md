# LotoPreneur

Plateforme de tirage numérique en marque blanche, développée par Transversal, qui finance des
projets entrepreneuriaux en Haïti via le Fonds LotoPreneur.

- Cahier des charges : [`docs/cahier-des-charges.md`](docs/cahier-des-charges.md)
- Plan de développement par lot : [`docs/phases/`](docs/phases/README.md)
- Instructions pour les agents de code : [`CLAUDE.md`](CLAUDE.md)

## Structure

```
backend/   Django 5.2 + DRF : portail web, back-office (/gestion/), API (/api/v1/), Celery
mobile/    Application Flutter joueur (Android, APK par opérateur)
docs/      Cahier des charges et prompts par lot
```

## Application mobile

Voir [`mobile/README.md`](mobile/README.md) : build par flavor, signature, test de bout en bout.

```bash
cd mobile
flutter pub get && flutter test
flutter run --flavor lotopreneur --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

## Démarrer en local avec Docker (recommandé)

Même image que sur Railway (`backend/Dockerfile`) ; PostgreSQL 18, Redis, web, worker, beat et
file des retraits :

```bash
docker compose up --build -d                       # http://localhost:8000
docker compose exec web python manage.py seed_demo --admin-password <mot-de-passe>
docker compose run --rm -e DJANGO_SETTINGS_MODULE=config.settings.test web python -m pytest --cov=apps
docker compose down                                # -v pour effacer aussi la base
```

PostgreSQL est exposé sur le port **5433** de l'hôte. Surcharges facultatives dans `backend/.env`.

## Démarrer le backend en local (sans Docker)

Prérequis : Python 3.12+, PostgreSQL 16, Redis 7.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # ajuster DATABASE_URL / REDIS_URL
python manage.py migrate
python manage.py createsuperuser  # identifiant = téléphone 509XXXXXXXX
python manage.py runserver
```

- Site : http://localhost:8000/ (français), `/ht/` (kreyòl), `/en/` (anglais)
- Back-office : http://localhost:8000/gestion/
- API : http://localhost:8000/api/v1/config/ — documentation Swagger : `/api/docs/`
- Santé : http://localhost:8000/health/
- Worker et beat : `celery -A config worker -B -l info -Q default,withdrawals`

Tests et qualité :

```bash
python -m pytest --cov=apps
ruff check . && ruff format --check .
```

## Déploiement Railway

Un projet Railway par opérateur, avec deux environnements : `demo` (branche `develop`) et
`production` (branche `main`).

Chaque service est construit avec `backend/Dockerfile`. Railway ne lit plus les fichiers
`backend/railway*.json` pour un nouveau service : leurs réglages (builder `DOCKERFILE`, commande
de démarrage, pre-deploy, healthcheck) se reportent à la main sur chaque service, comme décrit
dans `docs/mise-en-production.md` §2.

**Mode retenu : volume Railway, services séparés.** Le service `web` (fichier
`backend/railway.json`, `APP_PROCESSES=web+files`) porte le volume et exécute le site et la file
Celery `files` (seules tâches qui écrivent des fichiers : PDF des listes, rapport de
transparence, sauvegardes). Services `worker`, `withdrawals` et `beat` séparés
(`railway.worker.json`, `railway.withdrawals.json`, `railway.beat.json`) avec
`FILE_STORAGE=none` : sans volume, toute écriture de fichier y échoue explicitement. Plugins
PostgreSQL et Redis ; activer les sauvegardes Railway du volume et de PostgreSQL. Le volume
(détecté via `RAILWAY_VOLUME_MOUNT_PATH`) contient `media/`, `private_media/` (documents servis
uniquement par lien signé de 5 min) et `backups/`. Variante : un seul service avec
`APP_PROCESSES=all`.

Option R2 (plusieurs instances web) : ne pas définir `APP_PROCESSES`, ajouter les services
`worker`, `beat` et `withdrawals` (`railway.worker.json`, `railway.beat.json`,
`railway.withdrawals.json`, une instance pour les deux derniers) et les variables R2 (deux
buckets : `R2_BUCKET_NAME` public, `R2_PRIVATE_BUCKET_NAME` jamais public ; le déploiement est
bloqué s'ils sont confondus alors que `R2_PUBLIC_DOMAIN` est défini).

Variables à définir (voir `backend/.env.example`) : `DJANGO_SETTINGS_MODULE=config.settings.prod`,
`SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` et `REDIS_URL`
(références Railway), `APP_ENVIRONMENT` (`demo` ou `production`), `APP_PROCESSES` et
`FILE_STORAGE` (voir ci-dessus),
`SENTRY_DSN`. Procédure complète : `docs/mise-en-production.md`.
Les migrations s'exécutent en pre-deploy, `collectstatic` au build, et `/health/` sert de
healthcheck.

Premier accès au back-office en production (TOTP obligatoire, `ADMIN_REQUIRE_OTP=True`) : depuis
le shell Railway du service web, `python manage.py createsuperuser` puis
`python manage.py setup_totp 509XXXXXXXX` et scanner le QR code avec une application
d'authentification. En démo, `SMS_PROVIDER` est forcé sur `console` : le code OTP est `000000`.

## Notifications et exploitation

**Canaux** (gabarits ht/fr/en modifiables dans « Gabarits de notification ») :

| Variable | Rôle |
| --- | --- |
| `FIREBASE_CREDENTIALS_JSON` | compte de service Firebase (JSON complet) ; envoi direct aux appareils (FID) |
| `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` | emails via Resend (domaine d'envoi vérifié chez Resend) |
| `TWILIO_MESSAGING_SERVICE_SID` | SMS transactionnels (gain, annulation, retrait échoué), en plus des variables OTP |
| `ALERT_EMAILS` | destinataires supplémentaires des alertes (liste séparée par des virgules) |

En démo, push et SMS sont simulés et les emails s'affichent dans les journaux. Les gains, les
annulations, les retraits échoués et les versements du Fonds sont envoyés sur tous leurs canaux,
quelles que soient les préférences du joueur ; les autres événements respectent ses choix.

**Alertes aux administrateurs** (email + push + in-app, au plus une par heure et par type,
journal dans « Alertes d'exploitation ») : écart du registre (`check_ledger`), chaîne d'audit
rompue (contrôle à 3 h 15), tirage non publié à l'heure, solde PlopPlop insuffisant (file des
retraits suspendue), sauvegarde échouée, et Celery muet. Ce dernier cas est détecté par
`/health/`, qui envoie l'email sans passer par Celery : configurer une sonde externe
(UptimeRobot, Better Stack…) qui appelle `/health/` toutes les 5 minutes.

**Sauvegardes** : `pg_dump` chaque nuit à 2 h 30 vers le stockage `backups` (dossier
`backups/` du volume ; avec R2, bucket `R2_BACKUP_BUCKET_NAME`, par défaut le bucket privé),
rétention `BACKUP_RETENTION_DAYS` (30).
Le client PostgreSQL 18 (`pg_dump`) est inclus dans l'image (`backend/Dockerfile`) ; il doit
rester en version ≥ celle du serveur. Sauvegarde
manuelle : `python manage.py backup_db`. Restauration (testée) :

```bash
pg_restore --no-owner --clean --if-exists -d "$DATABASE_URL" lotopreneur-AAAAMMJJ-HHMMSS.dump
python manage.py check_ledger      # puis vérifier le registre
```

## PlopPlop

À configurer dans l'espace marchand PlopPlop pour chaque déploiement :

- **`lien_retour`** : `https://<domaine>/paiement/retour/` (l'app intercepte cette URL dans sa
  WebView) ;
- **`webhook_url`** : `https://<domaine>/api/v1/webhooks/plopplop/` (signature HMAC avec le
  `client_secret`) ;
- variables `PLOPPLOP_CLIENT_ID` et `PLOPPLOP_CLIENT_SECRET` sur Railway (production uniquement :
  en démo, les paiements sont simulés et la page de paiement est `/paiement/demo/<référence>/`).

Les frais de retrait estimés se règlent dans le back-office (« Règles de frais de retrait ») ;
les frais réels renvoyés par PlopPlop remplacent l'estimation au règlement. En démo, un retrait
vers un numéro qui se termine par `0000` échoue volontairement.

## Vérifier un tirage en ligne

Chaque tirage publié expose sa preuve sur `/api/v1/draws/<id>/proof/`. Le script autonome
`backend/scripts/verify_draw.py` (bibliothèque standard Python uniquement) refait tout le calcul :

```bash
python backend/scripts/verify_draw.py https://<domaine>/api/v1/draws/<id>/proof/ --drand
```

La répartition des recettes livrée par défaut (50 % prix, 25 % Fonds, 10 % taxes,
10 % exploitation, 5 % réserve) est **provisoire** : créez la règle définitive dans le
back-office (« Règles de répartition des recettes ») avant la mise en production.

## Tirage physique en direct (back-office)

1. Créer le tirage en mode « Physique » (lieu, diffusion, témoins), le programmer ; les ventes
   s'ouvrent et se clôturent automatiquement.
2. Après la clôture, chaque joueur voit son numéro d'ordre ; la liste PDF est publiée.
3. Après le direct : fiche du tirage → « Saisir les numéros tirés » (tous les numéros, dans
   l'ordre) + PV signé + lien vidéo.
4. Un **second administrateur** approuve la saisie dans « Validations à deux » : les résultats
   sont publiés et les gains déclarés.
5. Chèques : « Chèques de gains » → ajouter (gain, banque, numéro), puis, à la remise, saisir la
   pièce d'identité présentée et cocher la confirmation.

## Fonds LotoPreneur (back-office)

1. **Appel à projets** : « Appels à projets » → ajouter (départements, dates, enveloppe, plafond,
   secteurs, pièces demandées, grille), régler les 8 conditions d'éligibilité, puis action
   « Publier ». Une grille standard (5 critères pondérés) est fournie.
2. Les candidats déposent leur dossier depuis l'app ; à la soumission, le contrôle d'éligibilité
   est automatique et la liste des conditions non remplies leur est affichée. Le gestionnaire
   peut revoir une décision (motif obligatoire, journalisé).
3. **Notation** : fiche candidature → « Noter » ; chaque évaluateur déclare d'abord l'absence de
   conflit d'intérêts. Classement : lien « classement » dans la liste des appels.
4. **Sélection** : « Proposer la sélection » (montant et tranches) → un second administrateur
   valide dans « Validations à deux ».
5. **Versement** : sur la tranche, « Demander le versement » → validation par un second
   administrateur → envoi par la file des retraits PlopPlop (référence `FD-…`). Une tranche
   suivante exige une justification de l'usage de la précédente.
6. **Suivi** : le bénéficiaire envoie ses rapports depuis l'app ; l'équipe ajoute visites et
   clôture. Les « Histoires LotoPreneur » ne se publient qu'avec le consentement écrit signé.
7. **Minimum mensuel** : le 1er du mois, une proposition d'abondement est créée pour chaque
   département sous le minimum (« Abondements du Fonds » → « Décider » : opérateur, sponsor
   ou écarter avec motif), puis validée par un second administrateur.
8. **Sponsors** : fiche sponsor (niveau, logo, comptes ayant accès au portail
   `/espace-sponsor/`) ; chaque versement reçu s'enregistre dans « Contributions de sponsors ».
   Pages publiques : `/fonds/`, `/impact/` (indicateurs et rapports PDF mensuels),
   `/partenaires/`.
