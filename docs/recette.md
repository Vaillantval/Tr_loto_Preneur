# Rapport de recette — LotoPreneur V1 (lot 8)

Recette réalisée le 4 décembre 2026 sur la branche `lot-8-recette-pilote`, en environnement de
démo local (PostgreSQL 16, Redis, Gunicorn 3 workers, 2 vCPU partagés avec le générateur de
charge). Les points qui exigent les vrais services (PlopPlop, drand, Twilio, Firebase, Railway)
sont listés en fin de rapport : ils se vérifient sur l'environnement Railway de démo, puis en
production lors du tirage pilote.

## 1. Synthèse

| Domaine | Résultat |
| --- | --- |
| Tests automatisés backend | **323 tests verts**, couverture **98 %** (≥ 96 % sur wallet, payments, draws, prizes, accounting) |
| Tests application mobile | 57 tests verts (lot 6) |
| Revue de sécurité (ASVS niveau 2) | 5 anomalies trouvées, **toutes corrigées** et couvertes par des tests |
| `pip-audit` | aucune vulnérabilité connue |
| Test de charge | **2 100 achats en 5 min, 0 échec** ; clôture 4,9 s + tirage 1,0 s ; registre cohérent |
| Tirage en ligne de démonstration | publié et **vérifié par un tiers** avec `verify_draw.py` ; preuve falsifiée détectée |
| Tirage physique de démonstration | saisie, contrôle des numéros, double validation, chèques et remise : conforme |
| Points ouverts §14 | propositions ci-dessous, **décision de Transversal requise** |

## 2. Revue de sécurité (OWASP ASVS niveau 2)

Les contrôles sont automatisés dans `backend/apps/core/tests/test_security.py` (22 tests) et
complètent les tests de chaque application.

| Exigence | Vérification | Résultat |
| --- | --- | --- |
| Authentification (V2) | Argon2, politique de mot de passe, verrouillage après échecs, throttling du login, JWT à rotation et liste noire, jeton de rafraîchissement révoqué à la déconnexion, JWT falsifié ou expiré refusé | Conforme |
| Sessions back-office (V3) | TOTP obligatoire en production (`ADMIN_REQUIRE_OTP`), cookies `Secure`/`HttpOnly`, HSTS, `check --deploy` sans avertissement | Conforme |
| Contrôle d'accès (V4) | toutes les routes privées renvoient 401 sans jeton ; **IDOR** testé sur commandes, billets, dépôts, retraits, gains, notifications, candidatures au Fonds (accès au `public_id` d'un autre joueur → 404) ; tirage non publié et graine secrète jamais exposés ; rôles du back-office (auditeur en lecture seule, joueur sans accès) | Conforme |
| Validation et injection (V5) | ORM uniquement (aucun SQL brut) ; Markdown des pages assaini (`javascript:`, `<script>`, `onerror` retirés) ; paramètres malformés | **Anomalie 2 corrigée** |
| Fichiers (V12) | type réel vérifié (extension + signature) ; HTML, SVG, exécutable déguisé en PDF, HTML déguisé en PNG refusés ; médias privés non servis par URL publique ; stockage privé séparé du bucket public | **Anomalies 1, 4 et 5 corrigées** |
| En-têtes (V14) | HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options: DENY`, CSP | **Anomalie 3 corrigée** |
| CSRF | formulaires web protégés (requête sans jeton → 403) ; l'API JWT n'utilise pas de cookie | Conforme |
| Secrets (V6) | aucun motif de secret dans le dépôt (test automatique) ; `.env` ignoré ; `client_secret` PlopPlop uniquement côté serveur | Conforme |
| Dépendances | `pip-audit -r requirements.txt` : aucune vulnérabilité (aussi exécuté en CI) | Conforme |
| Journalisation (V7) | journal d'audit chaîné vérifié chaque nuit ; aucune donnée personnelle dans l'impact public | Conforme |

## 3. Anomalies et corrections

| # | Anomalie | Gravité | Correction |
| --- | --- | --- | --- |
| 1 | Les pièces des candidatures au Fonds acceptaient n'importe quel type de fichier (HTML, SVG, exécutable) | Haute | `apps/core/uploads.py` : `FileTypeValidator` (extension autorisée **et** signature du contenu) appliqué aux pièces du Fonds, aux consentements des récits, aux PV et vidéos de tirage physique et aux preuves de remise de chèque |
| 2 | Un octet nul (`%00`) dans un paramètre provoquait une erreur 500 (PostgreSQL) | Moyenne | `RejectNullBytesMiddleware` : réponse 400 |
| 3 | Pas d'en-tête `Content-Security-Policy` sur le portail et le back-office | Moyenne | `ContentSecurityPolicyMiddleware` (`default-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`) |
| 4 | Les documents KYC envoyés par l'API n'étaient pas validés (le validateur du modèle n'est pas appelé par DRF) | Haute | validation explicite dans le serializer KYC (`id_front`, `id_back` : documents ; `selfie` : image) |
| 5 | Documents privés (KYC, Fonds, PV) et sauvegardes de la base rangés par défaut dans le bucket R2 des médias publics : avec `R2_PUBLIC_DOMAIN`, ils devenaient lisibles par tous | Critique | bucket privé distinct `R2_PRIVATE_BUCKET_NAME` (sauvegardes par défaut dedans) ; contrôle `core.E001` qui bloque `migrate`, donc le déploiement, si les buckets sont confondus |

Messages d'erreur traduits en kreyòl et en anglais ; migrations `kyc 0002` et `fund 0003`.

## 4. Test de charge (Locust)

Procédure et scripts : `backend/loadtest/README.md`. Tirage départemental (10 pools,
département au choix), 400 joueurs crédités, 100 joueurs simultanés, 5 minutes.

| Mesure | Résultat | Objectif |
| --- | --- | --- |
| Achats payés | 2 100 (4 663 billets, 116 575 HTG) | 2 000 en 5 min |
| Échecs | 0 | 0 |
| Temps de réponse `POST /orders/` | médiane 570 ms, p95 1,0 s, max 1,3 s | — |
| Rejeux avec la même `Idempotency-Key` | 90, aucun billet en double | aucun doublon |
| Clôture des ventes (10 listes figées et hachées) | 4,9 s | |
| Tirage + crédit des 30 gains | 1,0 s | clôture + tirage < 60 s |
| Billets émis = billets payés | oui | |
| `check_ledger` / chaîne d'audit | cohérent / intacte | |

Les temps de réponse sont mesurés sur 2 vCPU partagés entre Gunicorn, PostgreSQL et Locust ;
sur Railway, refaire le test contre l'environnement de démo avant le pilote (même procédure,
`--host` vers le domaine de démo).

## 5. Tirages de démonstration

Données créées par `python manage.py seed_demo` (2 administrateurs, 20 joueurs, un tirage en
ligne départemental et un tirage physique national).

**Tirage en ligne** (85 billets, 10 pools) : clôture, tirage, 10 gains crédités
automatiquement. Vérification par un tiers : `verify_draw.py` et `engine.py` copiés seuls dans
un dossier vide (sans Django ni le reste du code), preuve téléchargée depuis
`/api/v1/draws/<id>/proof/` → « Tirage vérifié ». La même preuve avec un numéro gagnant modifié
→ « ÉCHEC : Gagnants différents », code de sortie 1. Le tirage du test de charge (4 663 billets)
a été vérifié de la même façon.

> drand n'étant pas joignable depuis l'environnement de recette, le round a été simulé. La
> vérification `--drand` contre les relais publics est à refaire sur Railway (démo puis pilote).

**Tirage physique** (39 billets, 3 gains fixes de 10 000 HTG) :

1. Saisie incomplète `3, 3, 0` refusée avec le détail : 3 accepté, 3 en double, 0 invalide.
2. Saisie complète avec PV (PDF vérifié) et lien vidéo ; numéro 52 > 39 billets écarté.
3. Validation par le même administrateur refusée ; validation par le second → résultats publiés,
   gains déclarés (3 × 3 333,33 HTG, reste d'arrondi de 0,01 HTG versé au Fonds).
4. Trois chèques émis (Unibank), un remis contre pièce d'identité et photo de remise : gain
   « payé », compte « chèques à payer » = 6 666,66 HTG pour les deux restants.
5. `check_ledger` cohérent, chaîne d'audit intacte.

## 6. À vérifier sur Railway (démo puis production)

| Point | Où | Responsable |
| --- | --- | --- |
| Dépôt et retrait réels avec le compte de test PlopPlop (retour, webhook, `paiement-verify`, délai 120 s) | démo Railway avec identifiants de test | Transversal + Claude |
| drand réel : `verify_draw.py --drand` sur un tirage publié | démo puis pilote | tiers indépendant |
| OTP et SMS Twilio vers un numéro Digicel et un numéro Natcom | démo | Transversal |
| Push Firebase sur un téléphone Android réel (APK de démo) | démo | Transversal |
| Construction de l'APK signé (`plugins.gradle.org` bloqué dans l'environnement de recette) | poste de développement ou CI | Transversal |
| Test de charge contre le domaine de démo | démo | Claude |
| Sauvegarde nocturne + restauration sur une base vierge | démo | Transversal |
| Sonde externe `/health/` toutes les 5 min | production | Transversal |

## 7. Points ouverts du cahier des charges (§14)

Propositions à valider par Transversal ; inscrire la décision et la date.

| Point | Proposition | Décision |
| --- | --- | --- |
| Répartition des recettes | garder la règle livrée pour le pilote : 50 % gains, 25 % Fonds, 10 % taxes, 10 % exploitation, 5 % réserve ; ajuster après avis fiscal | |
| Tirage pilote | 25 HTG le billet, en ligne, départemental (résidence), 50 % des ventes par département, 1 gagnant par département, seuil 0, max 20 billets par joueur | |
| PlopPlop | obtenir par écrit : levée ou maintien du délai de 120 s entre retraits, `webhook_url` activée, compte de test, grille de frais par méthode | |
| Paiement par carte | désactivé au lancement (conversion USD, frais, litiges) ; réévaluer après 3 mois | |
| Twilio | expéditeur alphanumérique « LotoPrenr » si accepté en Haïti, sinon numéro long ; budgéter le coût par SMS | |
| Contenus juridiques | CGU, Règlement, confidentialité, jeu responsable rédigés ou relus par un juriste, publiés dans le back-office avant l'ouverture | |
| Autorisation et comptes | autorisation réglementaire obtenue ; comptes PlopPlop, Railway, R2, Firebase, Twilio, Resend, domaine au nom de Transversal | |
| drand | accepté comme source publique d'aléa (League of Entropy) ; mentionné dans le Règlement avec le script de vérification | |

## 8. Bascule en production

Procédure détaillée : `docs/mise-en-production.md`. Fin de recette lorsque :

- les décisions du §7 sont inscrites ;
- `develop` est fusionnée dans `main` (PR relue) et la production déployée, `/health/` vert ;
- le tirage pilote est publié et vérifié par un tiers avec `verify_draw.py --drand`.
