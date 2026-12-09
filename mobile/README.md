# LotoPreneur — application joueur (Flutter)

Application Android (APK hors Play Store), en marque blanche, en kreyòl, français et anglais.
Elle consomme l'API `/api/v1/` du backend Django (voir `docs/cahier-des-charges.md` §9 et §10).

## Prérequis

- Flutter 3.50 (Dart 3.14), JDK 21, SDK Android (plateforme 36) ; Android 7.0 minimum (API 24,
  exigé par Firebase).
- Material vient du paquet `material_ui` (Flutter ≥ 3.47) : importer
  `package:material_ui/material_ui.dart`, jamais `package:flutter/material.dart`.

## Commandes (depuis `mobile/`)

```bash
flutter pub get
flutter gen-l10n                            # après modification des fichiers lib/l10n/*.arb
dart format -l 100 lib test
flutter analyze
flutter test --coverage                     # tests unitaires et widget (faux serveur)
flutter run --flavor lotopreneur --dart-define=API_BASE_URL=http://10.0.2.2:8000
flutter build apk --release --flavor lotopreneur \
  --dart-define=APP_FLAVOR=lotopreneur --dart-define=API_BASE_URL=https://demo.lotopreneur.ht
```

`10.0.2.2` est l'adresse de la machine hôte vue depuis l'émulateur Android ; le http en clair
n'est autorisé qu'en debug (`android/app/src/debug/AndroidManifest.xml`).

### Test de bout en bout contre un vrai backend (mode démo)

```bash
# backend : python manage.py runserver 127.0.0.1:8000, avec un tirage en ventes ouvertes
LOTO_BACKEND_URL=http://127.0.0.1:8000 flutter test test/integration
# après le tirage côté serveur, avec les identifiants affichés par la première phase :
LOTO_BACKEND_URL=… LOTO_PHASE=results LOTO_PHONE=509… LOTO_PASSWORD=… flutter test test/integration
```

## Architecture

| Dossier | Rôle |
| --- | --- |
| `lib/core/` | `Env` (dart-define), `Money` (centimes entiers, jamais de `double`), client `dio` |
| `lib/core/api/` | JWT + rafraîchissement automatique, `Accept-Language`, `Idempotency-Key`, erreurs `{code, message, details}` |
| `lib/data/` | modèles (parsing manuel, testé sur des réponses réelles capturées) et repositories par domaine |
| `lib/state/` | providers Riverpod (session, langue, configuration, données) |
| `lib/ui/` | routeur `go_router`, thème aux couleurs de l'opérateur, écrans |
| `lib/l10n/` | ARB ht, fr, en ; `ht_fallback.dart` charge le français pour les widgets Flutter en kreyòl |
| `test/fixtures/` | réponses JSON capturées sur le backend (jetons remplacés) |

Choix : modèles écrits à la main plutôt que `freezed`/génération OpenAPI. Ils sont peu nombreux,
lisibles, sans étape de génération, et vérifiés par `test/models_test.dart` sur les vraies
réponses de l'API.

Règles :

- **Argent** : `Money` uniquement ; les montants sont envoyés à l'API en texte (`"512.50"`).
- **Idempotence** : une clé par intention du joueur (achat, dépôt, retrait), réutilisée en cas
  de nouvel essai réseau, renouvelée quand le joueur change sa demande.
- **Paiement** : la WebView intercepte `/paiement/retour/` ; son paramètre `statut` n'est jamais
  cru : l'app interroge `GET deposits/{id}/` jusqu'au statut final (2 minutes maximum).
- **Langue** : chaque texte passe par `context.l10n` ; l'API reçoit la langue en `Accept-Language`.

## Marque blanche : ajouter un opérateur

1. `android/app/build.gradle.kts` : ajouter un `productFlavors.create("<operateur>")` avec son
   `applicationId` et son `app_name`.
2. Icônes : `android/app/src/<operateur>/res/mipmap-*/ic_launcher.png`.
3. Push (facultatif) : `google-services.json` du projet Firebase de l'opérateur dans
   `android/app/src/<operateur>/` (non versionné ; en CI, secret
   `GOOGLE_SERVICES_JSON_<OPERATEUR>`). Sans ce fichier, l'app fonctionne sans push.
4. CI : ajouter le flavor à la matrice de `.github/workflows/mobile-ci.yml` et la variable
   `API_BASE_URL_<OPERATEUR>`.

Couleurs, logo, langues, méthodes de paiement et bandeau DÉMO viennent de `GET config/` (modifiables
dans le back-office, sans nouvelle version de l'app).

## Signature et publication

- Clé de l'opérateur (`.jks`) jamais versionnée. En local : `android/key.properties`
  (`storeFile`, `storePassword`, `keyAlias`, `keyPassword`). En CI : secrets
  `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`,
  `ANDROID_KEY_PASSWORD`. Sans clé, l'APK est signé avec la clé de debug (démo uniquement).
- Publication : `API_BASE_URL=https://<domaine> ./scripts/release_android.sh` (ou un tag
  `mobile-vX.Y.Z` en CI) construit l'APK signé et crée la release GitHub « latest » avec l'asset
  `lotopreneur.apk`. Le site redirige son lien unique `/app/android/` vers
  `…/releases/latest/download/lotopreneur.apk` tant que le back-office n'a pas d'autre version
  publiée (« Versions de l'application » : APK déposé ou lien, nouveautés, SHA-256).
- L'app lit `app.latest_version` et `app.apk_url` (`/app/android/`) dans `config/` ; si la
  version minimale (« Paramètres de la plateforme ») est relevée, les anciennes versions
  affichent l'écran de mise à jour obligatoire.

## Limites connues

- Notifications : l'app enregistre l'appareil auprès de Firebase (FID, envoi direct) et l'envoie
  à `POST me/push-token/` à chaque connexion ; il est retiré à la déconnexion. Sans
  `google-services.json`, seules les notifications dans l'app fonctionnent.
- iOS : le code est commun, mais ni la signature ni Firebase ne sont configurés (APK Android
  uniquement au lancement).
