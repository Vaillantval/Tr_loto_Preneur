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
- [ ] Cloudflare R2 : **deux buckets** — `…-media` (public, servi par `media.<domaine>`) et
      `…-private` (jamais public : pas de domaine, pas d'accès `r2.dev`) ; une clé API limitée à
      ces deux buckets.
- [ ] PlopPlop : compte marchand de production, `client_id` / `client_secret`, compte de test.
- [ ] Twilio : service Verify (OTP) et Messaging Service (SMS), expéditeur validé pour Haïti.
- [ ] Firebase : projet de l'opérateur, compte de service (JSON), `google-services.json` pour
      l'APK.
- [ ] Resend : domaine d'envoi vérifié (SPF, DKIM).
- [ ] Sentry : projet Django.
- [ ] Sonde externe (UptimeRobot, Better Stack…).

## 2. Services Railway

Pour chaque environnement, créer les services ci-dessous (root directory `backend`), connecter
le dépôt, choisir la branche (`develop` pour la démo, `main` pour la production) et activer
**Wait for CI**.

| Service | Fichier de configuration | Instances |
| --- | --- | --- |
| web | `backend/railway.json` | 1 ou plus |
| worker | `backend/railway.worker.json` | 1 ou plus |
| beat | `backend/railway.beat.json` | **1 seule** |
| withdrawals | `backend/railway.withdrawals.json` | **1 seule** (file des retraits) |
| PostgreSQL, Redis | plugins Railway | — |

## 3. Variables d'environnement (production)

À définir comme variables partagées par les quatre services. Ne jamais les écrire dans le
dépôt. Générer `SECRET_KEY` avec
`python -c "import secrets; print(secrets.token_urlsafe(50))"`.

| Variable | Valeur |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `APP_ENVIRONMENT` | `production` (sinon paiements simulés et bandeau DÉMO) |
| `SECRET_KEY` | aléatoire, propre à l'environnement |
| `ALLOWED_HOSTS` | `<domaine>,www.<domaine>` |
| `CSRF_TRUSTED_ORIGINS` | `https://<domaine>,https://www.<domaine>` |
| `DATABASE_URL`, `REDIS_URL` | références Railway (`${{Postgres.DATABASE_URL}}`, `${{Redis.REDIS_URL}}`) |
| `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_ENDPOINT_URL` | clé R2 |
| `R2_BUCKET_NAME`, `R2_PUBLIC_DOMAIN` | bucket public et son domaine |
| `R2_PRIVATE_BUCKET_NAME` | bucket privé (documents et sauvegardes) — **obligatoire** : le déploiement échoue (`core.E001`) s'il est égal au bucket public |
| `PLOPPLOP_BASE_URL`, `PLOPPLOP_CLIENT_ID`, `PLOPPLOP_CLIENT_SECRET` | compte de production |
| `SMS_PROVIDER` | `twilio` |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID`, `TWILIO_MESSAGING_SERVICE_SID` | Twilio |
| `FIREBASE_CREDENTIALS_JSON` | contenu complet du JSON du compte de service |
| `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` | `LotoPreneur <noreply@<domaine>>` |
| `ALERT_EMAILS` | emails de l'équipe d'exploitation |
| `SENTRY_DSN` | Sentry |
| `ADMIN_REQUIRE_OTP` | `True` (valeur par défaut) |
| `API_DOCS_ENABLED` | `False` (valeur par défaut) |
| `RAILPACK_DEPLOY_APT_PACKAGES` | `postgresql-client` (service **worker**, pour les sauvegardes) |

## 4. Domaine et PlopPlop

- [ ] Railway → service web → *Custom domain* : `<domaine>` et `www.<domaine>` ; créer les
      enregistrements CNAME indiqués chez le registrar ; attendre le certificat TLS.
- [ ] Domaine `media.<domaine>` sur le bucket R2 public.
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

```bash
cd mobile
flutter build apk --release --flavor lotopreneur \
  --dart-define=APP_FLAVOR=lotopreneur --dart-define=API_BASE_URL=https://<domaine>
```

- [ ] Clé de signature de l'opérateur (`.jks`) conservée hors du dépôt, sauvegardée en lieu sûr.
- [ ] `google-services.json` du projet Firebase de production.
- [ ] APK publié sur la page de téléchargement ; version déclarée dans « Paramètres de la
      plateforme » si une mise à jour doit être forcée.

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
