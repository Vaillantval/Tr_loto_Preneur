# Lot 6 — Application Flutter (Android, APK)

## Contexte
L'API `/api/v1/` est disponible (lots 1–3 au minimum ; Fonds au lot 5). Schéma OpenAPI :
`/api/schema/` sur l'environnement démo. Référence : cahier des charges §9 et §10.

Endpoints du Fonds (lot 5) : `GET fund/calls/` et `fund/calls/{id}/` (conditions, grille),
`GET|POST fund/applications/`, `GET|PATCH fund/applications/{id}/` (brouillon),
`POST fund/applications/{id}/documents/` (multipart, `kind` ∈ id, business_plan, budget, photo,
other ; 10 Mo max), `POST fund/applications/{id}/submit/` (renvoie `eligibility_report` : liste
des conditions non remplies, à afficher au candidat), `POST fund/applications/{id}/reports/`
(rapport d'étape du bénéficiaire : texte, emplois, CA, photos), `GET fund/stories/`,
`GET impact/` (indicateurs publics + rapports de transparence PDF), `GET sponsors/`.

## Objectif
Une app joueur Android, distribuée en APK, en marque blanche (un flavor par opérateur), en
kreyòl/français/anglais, qui couvre inscription, tirages, achat de billets, paiement WebView,
wallet, retraits, gains et Fonds.

## Périmètre
- Créer `mobile/` (Flutter stable, Dart 3), `applicationId` par flavor (`lotopreneur` par
  défaut), `minSdk` 23.
- Architecture : `flutter_riverpod`, `go_router`, `dio` (intercepteurs : JWT + refresh
  automatique, `Accept-Language`, `Idempotency-Key` UUID sur orders/deposits/withdrawals, format
  d'erreur `{code, message, details}`), `flutter_secure_storage`, `freezed`/`json_serializable`
  ou client généré depuis OpenAPI (au choix, justifier).
- Démarrage : `GET config/` (mis en cache pour le hors-ligne) → thème (couleurs, logo),
  langues, bandeau DÉMO ; `GET app-version/` → mise à jour forcée si version < minimale
  (téléchargement de l'APK + `REQUEST_INSTALL_PACKAGES`).
- Langues : ARB ht, fr, en ; délégué Material/Cupertino qui renvoie le français pour `ht`.
- Paiement : `webview_flutter` sur `payment_url` ; interception de `/paiement/retour/` →
  fermeture → interrogation de `GET deposits/{id}/` jusqu'au statut final (avec délai max).
- Push : `firebase_messaging`, envoi du token à `POST me/push-token/` (endpoint au lot 7 ;
  prévoir l'appel).
- Écrans du §10, accessibilité (tailles de police système), mode sombre.
- Flavors : `android/app/build.gradle` avec un flavor par opérateur (nom, icône,
  `google-services.json`, URL API via `--dart-define`).
- CI : `.github/workflows/mobile-ci.yml` (`flutter analyze`, `flutter test`, build APK release
  signé avec la clé en secret GitHub, artefact + release GitHub sur tag `mobile-v*`).

## Définition de « fini »
- Tests unitaires (repositories, intercepteurs, parsing) et widget tests des écrans clés.
- Parcours complet en démo : inscription → dépôt simulé → achat → résultat → retrait.
- APK signé produit par la CI. PR vers `develop`.
