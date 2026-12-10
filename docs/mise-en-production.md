# Mise en production d'un opérateur

Procédure de bascule pour un opérateur (ici Transversal / LotoPreneur). À suivre dans l'ordre ;
cocher chaque case. Les étapes 1 à 4 se font une fois par opérateur, les suivantes à chaque mise
en production majeure.

## 1. Comptes et accès (au nom de l'opérateur)

- [ ] Autorisation réglementaire obtenue ; numéro de licence connu.
- [ ] Nom de domaine (ex. `lotopreneur.ht`) et accès au DNS.
- [ ] GitHub : dépôt, branches `develop` (démo) et `main` (production) protégées, PR relue
      obligatoire vers `main`.
- [ ] Railway : projet de l'opérateur, environnements `demo` et `production`.
- [ ] Stockage des fichiers : **volume Railway** (choix retenu, voir §2). Option R2 seulement
      si plusieurs instances web deviennent nécessaires (deux buckets, le privé jamais public).
- [ ] PlopPlop : compte marchand de production, `client_id` / `client_secret`, compte de test.
- [ ] Twilio : service Verify (OTP) et Messaging Service (SMS), expéditeur validé pour Haïti.
- [ ] Firebase : projet de l'opérateur, compte de service (JSON), `google-services.json` pour
      l'APK.
- [ ] Resend : domaine d'envoi vérifié (SPF, DKIM).
- [ ] Sentry : projet Django.
- [ ] Sonde externe (UptimeRobot, Better Stack…).

## 2. Services Railway (volume, services séparés)

Un volume Railway ne se monte que sur **un** service et interdit les réplicas. Le service `web`
porte donc le volume et exécute, en plus du site, la file Celery **`files`** : les seules tâches
qui écrivent des fichiers (PDF des listes de billets, rapport de transparence, sauvegardes de la
base). Les autres services n'ont pas le volume : avec `FILE_STORAGE=none`, toute tentative
d'écrire un fichier y provoque une erreur visible, au lieu d'un fichier perdu au redéploiement.

Pour chaque environnement (branche `develop` pour la démo, `main` pour la production), chaque
service applicatif est relié au dépôt avec le root directory `/backend` et construit avec le
**Dockerfile** (builder `DOCKERFILE`, chemin `Dockerfile`) :

| Service | Commande de démarrage | Variables propres | Volume | Instances |
| --- | --- | --- | --- | --- |
| `web` | `sh scripts/start.sh` | `APP_PROCESSES=web+files` | **oui**, monté sur `/data` | 1 |
| `worker` | `sh scripts/start_worker.sh` | `FILE_STORAGE=none` | non | 1 ou plus |
| `withdrawals` | `celery -A config worker -l info --concurrency 1 -Q withdrawals -n withdrawals@%h` | `FILE_STORAGE=none` | non | **1 seule** |
| `beat` | `celery -A config beat -l info --schedule /tmp/celerybeat-schedule` | `FILE_STORAGE=none` | non | **1 seule** |
| PostgreSQL, Redis | plugins Railway | — | — | — |

- **Les fichiers `backend/railway*.json` ne sont pas lus par Railway** : un service créé
  aujourd'hui ne peut plus pointer vers un fichier de configuration (option dépréciée). Ils
  restent la référence des réglages, à reporter **à la main** sur chaque service :
  - tous : builder `DOCKERFILE`, politique de redémarrage `ALWAYS` ;
  - `web` uniquement : pre-deploy `python manage.py migrate --noinput`, healthcheck `/health/`
    avec un délai de 60 s.
- Sans builder `DOCKERFILE` explicite, Railway reconstruit avec Railpack dès qu'un réglage
  change : l'image n'a alors ni les fichiers statiques (pages en erreur 500) ni `pg_dump` 18.
- **Wait for CI** : à activer seulement quand GitHub Actions tourne. Tant que le compte GitHub
  est verrouillé pour facturation, l'activer bloquerait tout déploiement.

- Les variables communes (§3) sont partagées par les quatre services.
- Sauvegardes : Railway → volume → *Backups* (automatiques quotidiennes) et sauvegardes de
  PostgreSQL. Les sauvegardes `pg_dump` de l'application sont écrites sur le même volume.
- Le volume contient `media/` (logos, images, PDF publiés, APK déposés), `private_media/`
  (KYC, dossiers du Fonds, PV : servis uniquement par lien signé de 5 minutes) et `backups/`.
- Si la file `files` n'est pas traitée (oubli de `APP_PROCESSES=web+files`), une alerte
  « PDF des listes de billets non générés » est envoyée 15 minutes après la clôture.
- Un redéploiement du service `web` le coupe quelques secondes (limite des volumes).
- Variante plus simple pour un petit opérateur : un seul service `web` avec
  `APP_PROCESSES=all` (site, workers et beat ensemble), sans les trois autres services.

## 3. Variables d'environnement (production)

À définir comme variables partagées par les quatre services. Ne jamais les écrire dans le
dépôt. Générer `SECRET_KEY` avec
`python -c "import secrets; print(secrets.token_urlsafe(50))"`.

| Variable | Valeur |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `APP_ENVIRONMENT` | `production` (sinon paiements simulés et bandeau DÉMO) |
| `SECRET_KEY` | aléatoire, propre à l'environnement |
| `ALLOWED_HOSTS` | `<domaine>,www.<domaine>,healthcheck.railway.app` (le healthcheck de Railway arrive avec cet hôte) |
| `CSRF_TRUSTED_ORIGINS` | `https://<domaine>,https://www.<domaine>` |
| `DATABASE_URL`, `REDIS_URL` | références Railway (`${{Postgres.DATABASE_URL}}`, `${{Redis.REDIS_URL}}`) |
| `APP_PROCESSES` | service `web` uniquement : `web+files` (voir §2) |
| `FILE_STORAGE` | `none` sur `worker`, `withdrawals` et `beat` (services sans volume) |
| `R2_…` | **ne pas définir** en mode volume (si `R2_BUCKET_NAME` est défini, les fichiers partent sur R2) |
| `DEFAULT_ANDROID_DOWNLOAD_URL` | facultatif ; par défaut l'APK de la dernière release GitHub |
| `PLOPPLOP_BASE_URL`, `PLOPPLOP_CLIENT_ID`, `PLOPPLOP_CLIENT_SECRET` | compte de production |
| `SMS_PROVIDER` | `twilio` |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID`, `TWILIO_MESSAGING_SERVICE_SID` | Twilio |
| `FIREBASE_CREDENTIALS_JSON` | contenu complet du JSON du compte de service |
| `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` | `LotoPreneur <noreply@<domaine>>` |
| `ALERT_EMAILS` | emails de l'équipe d'exploitation |
| `SENTRY_DSN` | Sentry |
| `ADMIN_REQUIRE_OTP` | `True` (valeur par défaut) |
| `API_DOCS_ENABLED` | `False` (valeur par défaut) |

## 4. Domaine et PlopPlop

- [ ] Railway → service web → *Custom domain* : `<domaine>` et `www.<domaine>` ; créer les
      enregistrements CNAME indiqués chez le registrar ; attendre le certificat TLS.
- [ ] Espace marchand PlopPlop :
  - `lien_retour` = `https://<domaine>/paiement/retour/`
  - `webhook_url` = `https://<domaine>/api/v1/webhooks/plopplop/`
- [ ] Sonde externe sur `https://<domaine>/health/` toutes les 5 minutes, alerte par email/SMS.

## 5. Validation sur la démo

Avant toute fusion vers `main`, sur l'environnement Railway de démo :

- [ ] `/health/` vert ; bandeau DÉMO visible.
- [ ] `python manage.py seed_demo --admin-password '…'` (shell Railway du service web).
- [ ] Parcours joueur complet depuis l'APK de démo : inscription, OTP, dépôt, achat, retrait.
- [ ] Tirage en ligne publié, puis vérifié par une personne extérieure :
      `python verify_draw.py https://demo.<domaine>/api/v1/draws/<id>/proof/ --drand`.
- [ ] Tirage physique complet avec deux administrateurs et un chèque remis.
- [ ] Test de charge (`backend/loadtest/README.md`) contre le domaine de démo.
- [ ] Sauvegarde de la nuit présente dans « Sauvegardes de la base » ; restauration testée sur
      une base vierge, puis `python manage.py check_ledger`.
- [ ] Avec les identifiants de **test** PlopPlop : un vrai dépôt (retour, webhook,
      `paiement-verify`) et un vrai retrait.

## 6. Bascule

- [ ] PR `develop` → `main` relue et approuvée ; CI verte (tests, couverture, `check --deploy`,
      `pip-audit`).
- [ ] Fusion : Railway déploie la production (migrations en pre-deploy). Suivre les journaux.
- [ ] `https://<domaine>/health/` → HTTP 200, `database`, `cache` et `celery` à `ok`.
- [ ] Superadmin (shell Railway du service web) :
      `python manage.py createsuperuser` puis `python manage.py setup_totp 509XXXXXXXX` ;
      scanner le QR code. Créer ensuite les comptes nominatifs du staff dans le back-office
      (au moins **deux administrateurs** pour la double validation) et leur TOTP.
- [ ] Back-office :
  - « Identité du site » complète (logos, couleurs, contacts, licence) ;
  - pages CGU, Règlement, Confidentialité, Jeu responsable publiées dans les trois langues
    (action « Publier une nouvelle version ») ;
  - « Paramètres de la plateforme » : plafonds, moyens de paiement actifs (carte désactivée si
    décidé), langues, version minimale de l'app ;
  - « Règles de répartition des recettes » : règle définitive ;
  - « Règles de frais de retrait » : grille PlopPlop ;
  - « Départements » actifs.
- [ ] `python manage.py backup_db` manuel → ligne « réussie » dans « Sauvegardes de la base ».
- [ ] `python manage.py check_ledger` → « Registre cohérent ».

## 7. Application Android

Le lien à communiquer (site, réseaux sociaux, affiches avec le QR code de `/telecharger/`) est
**toujours le même** : `https://<domaine>/app/`. Il envoie un téléphone Android vers l'APK, un
iPhone vers la version iOS si elle existe, un ordinateur vers la page de téléchargement.

Publier une version :

```bash
cd mobile
# 1. Augmenter version et build dans pubspec.yaml (ex. 1.0.1+2)
# 2. Construire, signer et publier la release GitHub « latest » (asset lotopreneur.apk)
API_BASE_URL=https://<domaine> ./scripts/release_android.sh
```

- [ ] Clé de signature de l'opérateur (`.jks` + mots de passe) conservée hors du dépôt et
      sauvegardée en deux lieux sûrs : **sans elle, aucune mise à jour n'est possible** (les
      joueurs devraient désinstaller l'app).
- [ ] `google-services.json` du projet Firebase de production.
- [ ] Back-office → « Versions de l'application » : créer la version (numéro, build,
      nouveautés en trois langues, « Android 7.0 »), avec soit le lien de la release GitHub, soit
      l'APK déposé (l'empreinte SHA-256 est calculée et affichée aux joueurs), puis cocher
      « publiée ». Sans version publiée, `/app/android/` sert la dernière release GitHub.
- [ ] Pour imposer la mise à jour : « Paramètres de la plateforme » → version minimale.
- [ ] Bannière d'invitation : « Identité du site » → Application mobile (activée par défaut,
      texte personnalisable).

## 8. Tirage pilote

- [ ] Tirage pilote créé avec les règles décidées (`docs/recette.md` §7), relu par un second
      administrateur **avant** l'ouverture des ventes (les règles sont alors figées).
- [ ] Solde marchand PlopPlop suffisant pour les retraits attendus.
- [ ] Le jour du tirage : suivre « Alertes d'exploitation », la publication automatique, puis
      faire vérifier le tirage par un tiers avec `verify_draw.py --drand`.
- [ ] Gains crédités ; premiers retraits réussis.

## 9. Retour arrière

- Incident applicatif : Railway → service → *Deployments* → redéployer la version précédente
  (les migrations sont rétrocompatibles par lot ; vérifier avant toute migration destructive).
- Incident de données : suspendre les ventes (fermer le tirage en cours via une annulation
  validée à deux si nécessaire), restaurer la dernière sauvegarde dans une **nouvelle** base,
  contrôler `check_ledger` et la chaîne d'audit, puis basculer `DATABASE_URL`.
- Fuite d'un secret : le révoquer chez le fournisseur, générer le nouveau, mettre à jour la
  variable Railway (redéploiement automatique). Pour `SECRET_KEY`, toutes les sessions et
  jetons sont invalidés : les joueurs se reconnectent.
