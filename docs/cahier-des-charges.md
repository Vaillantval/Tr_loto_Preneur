# LotoPreneur — Cahier des charges technique

> Copie de travail du cahier des charges (source : document partagé « LotoPreneur — Cahier des charges technique », déc. 2026).
> En cas d'écart, ce fichier fait foi pour le code ; toute évolution des règles se fait ici, dans une PR.

## 1. Contexte et principes

LotoPreneur est une plateforme de tirage numérique en marque blanche, développée par Transversal, qui finance des projets entrepreneuriaux via un Fonds alimenté par une part des ventes. Ce document fixe l'architecture et les règles techniques de la V1 de la note conceptuelle ; la V2 « LotoPreneur+ » est écartée.

**Périmètre du MVP** : inscription, wallet, achat de billets, tirages en ligne et physiques, gains, retraits, back-office, Fonds LotoPreneur complet (appels à projets, sélection, décaissement, suivi, Histoires), portail sponsors, tableau de bord public d'impact.

**Principes directeurs**

1. **Tout est paramétrable, rien n'est rétroactif.** Les règles d'un tirage sont modifiables jusqu'à l'ouverture des ventes, puis figées (copie de la configuration + empreinte SHA-256 stockées dans le tirage).
2. **Chaque gourde est tracée.** Tout mouvement d'argent passe par un registre en double entrée ; aucun solde n'est modifié directement.
3. **Le hasard est vérifiable.** En ligne : liste des billets hachée et publiée avant la graine. Physique : numéros d'ordre publiés avant le tirage, procès-verbal après.
4. **Un opérateur = un déploiement.** Base, compte PlopPlop, domaine et APK séparés par opérateur.
5. **Double validation des actions sensibles** : déclaration de gagnants, annulation de tirage, décaissement du Fonds.
6. **Journal d'audit non modifiable** pour toute action d'administration.

## 2. Architecture et stack

Un backend Django unique sert le portail web public (templates), le back-office et l'API REST consommée par l'app Flutter ; les traitements planifiés et la file de retraits tournent dans Celery. La page de paiement PlopPlop s'ouvre dans le navigateur ou dans une WebView de l'app ; PlopPlop confirme par webhook.

| Couche | Choix | Rôle |
| --- | --- | --- |
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework | portail, back-office, API v1 |
| Auth API | JWT (djangorestframework-simplejwt), rotation des refresh tokens | sessions mobiles |
| Base de données | PostgreSQL (Railway) | données, registre comptable |
| Tâches | Celery + Celery Beat + Redis (Railway) | clôtures, tirages, retraits, réconciliation, expirations |
| Fichiers | Cloudflare R2 (django-storages) | logos, PV, vidéos, pièces KYC, dossiers Fonds |
| Email | Resend | reçus, notifications |
| SMS / OTP | Twilio Verify, derrière une interface fournisseur interchangeable | OTP téléphone |
| Push | Firebase Cloud Messaging (Admin SDK côté Django) | résultats, gains, retraits |
| Paiements | PlopPlop (paiement par redirection, retraits marchand) | dépôts, achats, retraits |
| Mobile | Flutter (Android, distribution APK) + WebView pour le paiement | app joueur |
| Langues | Kreyòl (ht), français (fr, défaut), anglais (en) | i18n Django + ARB Flutter |
| Fuseau | America/Port-au-Prince (heure d'été gérée par zoneinfo) | toutes les échéances |

**Services Railway par opérateur** : `web` (gunicorn), `worker` (Celery), `beat` (Celery Beat), PostgreSQL, Redis. Un environnement `demo` distinct de `production`, avec un bandeau « DÉMO » permanent.

## 3. Configuration de la plateforme

Trois niveaux : l'identité de l'opérateur (site), les interrupteurs globaux (superadmin) et les règles de chaque tirage (admin).

### 3.1 Identité de l'opérateur (marque blanche)

Singleton `SiteSettings` éditable dans le back-office : nom commercial, logo clair et sombre, favicon, icône, couleurs primaire et secondaire, slogan, adresse, téléphones, email, WhatsApp, réseaux sociaux, textes de header et footer, liens de menu, mentions légales, entité juridique et numéro de licence.

Pages éditables (`Page`) traduites dans les trois langues : À propos, Conditions générales, Règlement du jeu, Politique de confidentialité, Jeu responsable, FAQ, Contact. Le Règlement, les CGU et la Politique de confidentialité sont versionnés ; chaque joueur accepte une version précise (`TermsAcceptance`).

L'app Flutter lit l'identité via `GET /api/v1/config/`. Le nom et l'icône de l'APK sont fixés à la compilation par un flavor Flutter par opérateur.

### 3.2 Interrupteurs globaux (superadmin)

| Paramètre | Valeurs | Effet |
| --- | --- | --- |
| mode démo | variable d'environnement `APP_ENVIRONMENT` | bandeau DÉMO, paiements simulés, aucun appel PlopPlop réel |
| `otp_required` | oui / non | vérification OTP du téléphone à l'inscription |
| `kyc_level_required_for_withdrawal` | 0, 1, 2 | niveau KYC exigé pour retirer (0 au lancement) |
| `deposit_withdrawable` | oui / non | le solde déposé est retirable, ou seulement les gains |
| `withdrawal_min` / `withdrawal_max` / `withdrawal_daily_max` | HTG | plafonds de retrait |
| frais de retrait | à la charge du joueur | frais PlopPlop calculés et affichés avant confirmation |
| `prize_claim_days` | jours | délai de réclamation, puis gain versé au Fonds |
| répartition des recettes | taux en % (`RevenueSplitRule`) | prix, Fonds, taxes, frais, exploitation, réserve |
| `fund_monthly_minimum` | HTG par département | minimum garanti du Fonds, abondé si besoin |
| `enabled_languages` | ht, fr, en (défaut fr) | langues actives |
| `enabled_payment_methods` | moncash, natcash, kashpaw, carte | méthodes proposées |

Toute modification est journalisée avec l'ancienne et la nouvelle valeur.

### 3.3 Règles d'un tirage (admin)

| Paramètre | Valeurs |
| --- | --- |
| Mode géographique | départemental (un sous-tirage par département) ou national (lieu ignoré) |
| Mode de tirage | en ligne automatique ou physique en direct |
| Prix du billet | HTG |
| Type de gain | montant fixe ou pourcentage des ventes (du département ou du tirage) |
| Nombre de gagnants | par département (départemental) ou total (national) ; gain partagé à parts égales, reste d'arrondi au Fonds |
| Ouverture et clôture des ventes | date et heure (Port-au-Prince) |
| Date et heure du tirage | doit suivre la clôture |
| Billets max par joueur | nombre |
| Seuil minimum de billets | nombre, par département ou total |
| Action si seuil non atteint | maintenir, reporter au tirage suivant, basculer vers un tirage national, annuler et rembourser |
| Récurrence | aucune ou hebdomadaire (jour + heure), via un modèle de tirage |
| Champs du tirage physique | lieu, lien de diffusion, huissier ou témoins, méthode de tirage |

En mode départemental, une même personne ne peut gagner que dans un seul département par tirage.

Choix d'implémentation (lot 3), modifiables par tirage :

- **Département du billet** (`department_choice`) : département de résidence du joueur (par
  défaut, limite la concentration des joueurs sur les départements à faible participation) ou
  libre choix.
- **Un seul gain par joueur et par tirage** (`one_prize_per_player`, activé par défaut) : appliqué
  aussi au sein d'un même pool.
- **Regroupement national** : le pool national créé reprend la somme des gagnants et des gains
  fixes des pools regroupés.
- **Report** : les billets passent au prochain tirage *ouvert* du même modèle ; s'il n'y en a
  pas, la décision est refusée.
- **Gain fixe garanti** : si la provision pour gains ne suffit pas, l'écart est complété par une
  écriture « apports de l'opérateur ».
- **Gain en pourcentage** : la part « prix » de la ventilation est égale au pourcentage du tirage ;
  les autres postes se partagent le reste au prorata de la règle de répartition.

## 4. Modèle de données

13 apps Django ; montants en `Decimal(14,2)` HTG, identifiants publics en UUID, `created_at` / `updated_at` sur chaque table métier.

| App | Modèles principaux | Points clés |
| --- | --- | --- |
| `core` | `SiteSettings`, `PlatformSettings`, `Page`, `PageVersion`, `Department`, `MenuLink` | 10 départements chargés par migration ; traductions via django-modeltranslation |
| `accounts` | `User` (téléphone = identifiant), `Profile`, `Role`, `OTPChallenge`, `TermsAcceptance`, `Device` | rôles : superadmin, admin, auditeur, gestionnaire Fonds, sponsor, joueur |
| `kyc` | `KYCProfile`, `KYCDocument`, `KYCReview` | niveaux 0 à 2 ; fondations posées, non exigées au lancement |
| `wallet` | `Wallet`, `LedgerAccount`, `LedgerEntry`, `LedgerLine` | double entrée ; solde = somme des lignes |
| `payments` | `Deposit`, `PaymentWebhookEvent`, `Withdrawal`, `WithdrawalAttempt`, `Reconciliation` | référence unique par opération ; états explicites |
| `draws` | `DrawTemplate`, `Draw`, `DrawPool`, `Ticket`, `DrawSnapshot`, `DrawResult`, `PhysicalDrawRecord`, `DrawCancellation` | config figée + SHA-256 à l'ouverture des ventes |
| `prizes` | `Prize`, `PrizeCheque` | gain en ligne → wallet ; gain physique → chèque |
| `accounting` | `RevenueSplitRule`, `SaleAllocation`, `FundTopUp` | ventilation de chaque vente selon les taux en vigueur |
| `fund` | `FundCall`, `EligibilityRule`, `Application`, `ScoringGrid`, `Score`, `Selection`, `Disbursement`, `ProjectFollowUp`, `Story` | conditions d'éligibilité activables une à une |
| `sponsors` | `Sponsor`, `Sponsorship`, `SponsorContribution` | abondement du minimum garanti, visibilité |
| `impact` | `ImpactSnapshot` (calculé chaque nuit) | tableau de bord public en lecture seule |
| `notifications` | `Notification`, `NotificationTemplate` (ht/fr/en), `PushToken` | canaux : push, email, SMS, in-app |
| `audit` | `AuditLog` (append-only, chaîné), `Approval` (double validation) | jamais modifié ni supprimé via l'ORM |

### États des objets critiques

- **Draw** : brouillon → programmé → ventes ouvertes → ventes clôturées → (décision requise) → tirage en cours → résultats en attente de validation → publié → clos ; ou annulé (depuis tout état avant publié).
- **Ticket** : en attente de paiement → valide → gagnant / perdant ; ou remboursé, reporté.
- **Deposit** : créé → en attente → confirmé ; ou échoué, expiré.
- **Withdrawal** : demandé → en file → envoyé → réussi ; ou échoué (montant recrédité), remboursé.
- **Prize** : déclaré → crédité (en ligne) ou chèque émis → chèque remis (physique) ; ou expiré → versé au Fonds.
- **Application (Fonds)** : brouillon → soumise → éligible / inéligible → notée → sélectionnée / rejetée → financée → en suivi → clôturée.

### Numéro de billet

Code public lisible (`LP-2026W49-OUE-7K3F9Q` : semaine, département, suffixe aléatoire) et, à la clôture, numéro d'ordre séquentiel dans son pool (1 à N) utilisé pour le tirage.

## 5. Moteur de tirage

### 5.1 Clôture (commune aux deux modes)

1. Celery Beat déclenche la clôture à l'heure exacte (tâche « tick » chaque minute qui traite les tirages échus) ; les achats en cours de paiement à cet instant sont remboursés au wallet s'ils sont confirmés après.
2. Les billets valides de chaque pool sont triés par date de paiement puis par code, et numérotés de 1 à N.
3. La liste canonique (CSV : numéro d'ordre, code billet, identifiant joueur masqué) est hachée en SHA-256 ; l'empreinte et un PDF de la liste sont publiés sur la page du tirage.
4. Le seuil minimum est vérifié par pool. S'il n'est pas atteint, le tirage passe à l'état « décision requise » avec l'action par défaut présélectionnée ; l'admin confirme ou change l'action, et la décision est notifiée aux joueurs concernés.

### 5.2 Tirage en ligne automatique (vérifiable)

1. **Engagement** : à l'ouverture des ventes, le serveur génère une graine secrète S et publie SHA-256(S).
2. **Source publique** : valeur aléatoire drand (League of Entropy) du premier round postérieur à l'heure du tirage, numéro de round annoncé à l'avance.
3. **Graine finale** = SHA-256(S ‖ valeur drand ‖ empreinte de la liste).
4. **Sélection** : pour chaque gagnant i, indice = HMAC-SHA256(graine, « pool:i ») réduit modulo N par échantillonnage de rejet (pas de biais). Indice déjà tiré, ou joueur déjà gagnant dans un autre département → itération suivante. Pools traités dans un ordre publié à l'avance.
5. **Publication** : S, round drand, graine finale et gagnants publiés ; script de vérification open source.
6. drand injoignable : attente et nouvelles tentatives ; après un délai paramétrable, alerte admin et report possible avec double validation.

### 5.3 Tirage physique en direct

1. À la création : lieu, date et heure, lien de diffusion, huissier ou témoins, méthode (boules 0 à 9 par position).
2. Après la clôture, chaque joueur voit son numéro d'ordre ; la liste PDF et son empreinte sont publiées.
3. En direct, on tire autant de chiffres que N en compte. Nombre nul, supérieur à N, déjà sorti, ou désignant un joueur déjà gagnant → écarté, on retire.
4. Un admin saisit les numéros gagnants, téléverse le PV signé et la vidéo (lien ou fichier) ; un second admin valide ; publication.
5. Gains payés par chèque : banque, numéro, date d'émission, puis remise (date, pièce d'identité vérifiée en personne, photo ou signature).

Mise en œuvre (lot 4) : écran « Saisir les numéros tirés » sur la fiche du tirage dans le
back-office (nombre de billets et de chiffres à tirer par pool) ; tous les numéros sortis sont
saisis dans l'ordre et contrôlés comme dans le moteur en ligne (0, au-delà de N, déjà sorti,
joueur déjà gagnant, surnombre) ; la saisie crée une demande de validation que seul un second
administrateur peut approuver. Rien n'est public avant cette validation ; le PV signé est alors
publié avec les numéros tirés. Comptabilité des chèques : provision prix → chèques à payer
(émission) → compte bancaire (remise) ; chèque non remis dans le délai → annulé, montant au
Fonds du département.

### 5.4 Annulation exceptionnelle

Motifs : incident technique, fraude détectée, décision d'une autorité, force majeure, seuil non atteint. Deux admins, motif écrit, choix pour les billets : remboursement au LotoWallet ou report au tirage suivant. Notification push, email et SMS.

## 6. Paiements PlopPlop et LotoWallet

Tout l'argent entre par un dépôt PlopPlop sur le LotoWallet et ressort par un retrait marchand PlopPlop ; les billets sont toujours payés depuis le wallet. Référence : https://plopplop.solutionip.app/paiement-doc (v1.4+).

### 6.1 Achat de billets

1. Le joueur choisit le tirage, le département (si départemental) et le nombre de billets ; une commande est créée.
2. Solde suffisant : débit du wallet, billets émis immédiatement.
3. Solde insuffisant : dépôt du montant manquant (minimum 20 HTG imposé par PlopPlop) lié à la commande ; à la confirmation, crédit puis débit du wallet et émission des billets.
4. Confirmation après la clôture : l'argent reste sur le wallet, le joueur est prévenu.

### 6.2 Dépôt (paiement par redirection)

1. `POST api/paiement-marchand` avec `refference_id` unique (`DEP-<uuid>`) et la méthode choisie (moncash, natcash, kashpaw, carte ou all), selon les méthodes activées.
2. Redirection vers l'URL renvoyée ; dans l'app, WebView.
3. PlopPlop renvoie vers le `lien_retour` unique du compte marchand : page Django `/paiement/retour/`. Le paramètre `statut` de l'URL n'est jamais cru. La WebView intercepte cette URL, se ferme, et l'app interroge `GET /api/v1/deposits/{id}/`.
4. Confirmation par le webhook `transaction.status_changed` (en-tête `X-Webhook-Signature: sha256=<hmac>` vérifié avec le `client_secret`) ou par `api/paiement-verify` (`trans_status` = `ok`).
5. Chaque webhook est stocké brut, acquitté en 2xx immédiatement, traité de façon idempotente par Celery.
6. Réconciliation toutes les 5 minutes des dépôts en attente via `paiement-verify` ; expiration après 24 h.

### 6.3 Retrait

1. Saisie du montant, de la méthode (moncash ou natcash) et du numéro ; frais estimés et total affichés avant confirmation.
2. Contrôles : plafonds, retirabilité du solde déposé, niveau KYC exigé (0 au lancement).
3. Montant + frais estimés bloqués sur le wallet ; le retrait entre dans une file Celery dédiée (`withdrawals`, concurrence 1).
4. Le worker enchaîne : `POST api/auth/marchand` → `POST api/auth/marchand/withdrawal-token` (signature HMAC-SHA256 hex de `amount|method|recipient|reference|timestamp` avec le `client_secret`, timestamp ±5 min, jeton valable 2 min, usage unique) → `POST api/withdraw/marchand` (paramètres identiques). Le `client_secret` ne quitte jamais le serveur.
5. Succès : frais réels (`fee`) remplacent l'estimation, écart régularisé. Échec : montant libéré. `pending` : suivi par `api/withdraw/marchand/verify`. Codes d'erreur à gérer : `INSUFFICIENT_BALANCE`, `TOKEN_ALREADY_USED`, `API_TRANSFER_FAILED`, `DUPLICATE_REFERENCE` (409), `WITHDRAWAL_COOLDOWN` (429).
6. **Contrainte** : 120 s entre deux retraits depuis la même IP (≈ 28 retraits/heure). La file affiche sa position au joueur.

### 6.4 Solde marchand

`GET api/marchand/balance` (jeton marchand) toutes les heures, avant chaque tirage et avant chaque retrait ; alerte si solde disponible < gains à verser + retraits en file.

### 6.5 Registre comptable

Le wallet d'un joueur se compose de trois comptes de passif : **dépôts** (`available`), **gains** (`winnings`, toujours retirables) et **bloqué** (`locked`, retraits en cours). Les dépôts sont retirables si `deposit_withdrawable` est actif. Un achat consomme les dépôts d'abord, puis les gains ; un retrait bloque les gains d'abord, puis les dépôts. Le compte `plopplop_balance` (actif) suit le solde marchand PlopPlop et doit pouvoir être rapproché de `GET api/marchand/balance`.

| Opération | Débit | Crédit |
| --- | --- | --- |
| Dépôt confirmé | Solde marchand PlopPlop | Wallet joueur (dépôts) |
| Achat de billet | Wallet joueur (dépôts puis gains) | Ventes du tirage |
| Ventilation de la vente | Ventes du tirage | Prix, Fonds, taxes, exploitation, réserve |
| Gain en ligne | Provision prix | Wallet joueur (gains) |
| Retrait — blocage | Wallet joueur (gains puis dépôts) | Wallet joueur (bloqué) |
| Retrait — réussi | Wallet joueur (bloqué) | Solde marchand PlopPlop (montant + frais réels) ; écart d'estimation rendu au joueur ou absorbé par l'exploitation |
| Retrait — échoué | Wallet joueur (bloqué) | Comptes d'origine |
| Remboursement | Ventes du tirage | Wallet joueur (dépôts) |
| Gain expiré | Provision prix | Fonds LotoPreneur |

### 6.6 Mode démo

Adaptateur PlopPlop simulé : paiements confirmés par un bouton de test, retraits simulés. L'environnement démo n'a pas les clés PlopPlop de production.

## 7. Fonds LotoPreneur, sponsors et impact

### 7.1 Alimentation

- Part des ventes selon la répartition en vigueur, par département d'origine du billet (national : département de résidence déclaré, sinon fonds national).
- Gains expirés et restes d'arrondi des partages.
- Contributions des sponsors.
- Abondement de fin de mois : si un département n'atteint pas `fund_monthly_minimum`, un `FundTopUp` (opérateur ou sponsor) complète, avec double validation.

### 7.2 Appel à projets

1. Le gestionnaire Fonds crée un appel : départements, période, enveloppe, plafond par projet, secteurs autorisés, pièces demandées, grille de notation.
2. Conditions d'éligibilité activables une à une : âge minimum, compte vérifié, résidence dans le département, secteur autorisé, délai de carence pour un ancien bénéficiaire, montant demandé sous le plafond, exclusion des employés de l'opérateur et de leurs proches, dossier minimum (description, budget, usage des fonds).
3. Tout le monde peut candidater (site ou app), sans avoir acheté de billet ; éligibilité vérifiée automatiquement, revue manuelle possible.
4. Notation critère par critère ; classement calculé.
5. Sélection par l'admin, validée par un second admin, publiée.
6. Décaissement en une ou plusieurs tranches par retrait PlopPlop, chaque tranche approuvée et justifiée.
7. Suivi : rapports d'étape (texte, photos, chiffres), visites, indicateurs (emplois créés, chiffre d'affaires), clôture.
8. Histoires LotoPreneur publiées avec consentement écrit enregistré.

### 7.3 Portail sponsors

Profil et logo, contributions (montant, affectation département ou appel), historique, rapports d'impact des projets soutenus, visibilité selon le niveau de partenariat.

### 7.4 Tableau de bord public d'impact

Calculé chaque nuit, sans données personnelles : billets vendus, montants versés au Fonds par département, gains payés, projets financés, montants décaissés, emplois déclarés, histoires publiées, rapport de transparence mensuel PDF.

## 8. Comptes, rôles, OTP et KYC

### 8.1 Inscription et connexion

- Champs : téléphone (509XXXXXXXX), nom, prénom, date de naissance (18 ans minimum, déclaré), département de résidence, langue, mot de passe ou PIN à 6 chiffres, acceptation des CGU et du Règlement (version enregistrée). Email facultatif.
- `otp_required` actif : code Twilio Verify par SMS, compte inactif jusqu'à sa saisie.
- Connexion : téléphone + mot de passe ou PIN ; JWT avec refresh rotatif ; verrouillage temporaire après 5 échecs.
- Réinitialisation par OTP SMS (ou email si renseigné).
- Fournisseur SMS derrière une interface `SmsProvider` (Twilio par défaut, remplaçable).

### 8.2 Rôles

| Rôle | Peut |
| --- | --- |
| Superadmin | interrupteurs globaux, gestion des admins, tout le reste |
| Admin | tirages, résultats, annulations (avec un second admin), retraits bloqués, contenu du site |
| Gestionnaire Fonds | appels à projets, éligibilité, notation, propositions de sélection et de décaissement |
| Auditeur | lecture seule sur tout, export du journal d'audit et des rapports |
| Sponsor | son portail, ses contributions, les rapports des projets soutenus |
| Joueur | wallet, billets, gains, retraits, candidatures au Fonds |

Comptes staff : double authentification TOTP.

### 8.3 Fondations KYC (désactivées au lancement)

| Niveau | Exigence | Usage prévu |
| --- | --- | --- |
| 0 | téléphone (vérifié si OTP actif) | jeu et retraits au lancement |
| 1 | CIN ou NIF saisi + photo recto/verso | plafonds de retrait relevés |
| 2 | selfie + validation manuelle | gros gains, candidature financée |

Modèles, téléversement privé vers R2, file de revue et décisions livrés ; `kyc_level_required_for_withdrawal` = 0 par défaut.

## 9. API REST

`/api/v1/`, OpenAPI (drf-spectacular, Swagger `/api/docs/` hors production), JSON, langue selon `Accept-Language`.

| Domaine | Endpoints |
| --- | --- |
| Configuration | `GET config/`, `GET app-version/` |
| Pages | `GET pages/`, `GET pages/{slug}/` |
| Auth | `POST auth/register/`, `auth/otp/send/`, `auth/otp/verify/`, `auth/login/`, `auth/refresh/`, `auth/logout/`, `auth/password/reset/`, `auth/password/reset/confirm/` |
| Profil | `GET/PATCH me/`, `POST me/terms/accept/`, `POST me/push-token/`, `GET/POST me/kyc/` |
| Référentiels | `GET departments/` |
| Tirages | `GET draws/`, `GET draws/{id}/`, `GET draws/{id}/results/`, `GET draws/{id}/proof/` |
| Billets | `POST orders/`, `GET orders/{id}/`, `GET tickets/`, `GET tickets/{code}/` |
| Wallet | `GET wallet/`, `GET wallet/transactions/` |
| Dépôts | `POST deposits/` → URL de paiement, `GET deposits/{id}/` |
| Retraits | `POST withdrawals/quote/`, `POST withdrawals/`, `GET withdrawals/`, `GET withdrawals/{id}/` |
| Gains | `GET prizes/` |
| Fonds | `GET fund/calls/`, `GET fund/calls/{id}/`, `POST fund/applications/`, `GET/PATCH fund/applications/{id}/`, `POST fund/applications/{id}/submit/`, `POST fund/applications/{id}/reports/`, `GET fund/stories/` |
| Impact | `GET impact/` |
| Notifications | `GET notifications/`, `POST notifications/{id}/read/` |
| Webhooks | `POST webhooks/plopplop/` (sans JWT, signature HMAC obligatoire) |

Règles : pagination par curseur ; en-tête `Idempotency-Key` obligatoire sur `orders`, `deposits`, `withdrawals` ; throttling (auth 5/min, OTP 6/h, retraits 3/h par joueur) ; erreurs `{code, message, details}` traduites. Le back-office reste en Django (admin + vues dédiées) et n'est pas exposé à l'API mobile.

## 10. Application Flutter

APK hors Play Store, un flavor par opérateur, mise à jour forcée pilotée par `app-version/`.

| Besoin | Paquet |
| --- | --- |
| État | flutter_riverpod |
| Navigation | go_router |
| HTTP | dio (JWT, refresh, `Accept-Language`, `Idempotency-Key`) |
| Stockage sécurisé | flutter_secure_storage |
| Paiement | webview_flutter (interception du `lien_retour`) |
| Push | firebase_messaging (l'app envoie son token, Django gère les topics) |
| Langues | flutter_localizations + ARB ht, fr, en (délégué Material français pour `ht`) |
| Mise à jour APK | téléchargement depuis `app-version/` + installation Android |

Écrans : accueil (prochains tirages, compte à rebours, résultats, bandeau DÉMO) ; inscription / OTP / connexion / mot de passe oublié ; détail d'un tirage ; paiement WebView ; mes billets ; résultats et preuves ; LotoWallet (dépôt, retrait, historique) ; mes gains ; Fonds (appels, candidature, suivi, Histoires) ; profil.

## 11. Sécurité, audit et conformité

| Risque | Parade |
| --- | --- |
| Manipulation du tirage en ligne | engagement sur la graine, drand, liste hachée avant tirage, script public |
| Fausse déclaration de gagnant (physique) | numéros d'ordre publiés avant, PV et vidéo, saisie + validation par deux admins |
| Modification des règles après coup | configuration figée et hachée à l'ouverture des ventes |
| Double crédit d'un dépôt | référence unique, traitement idempotent, `select_for_update` |
| Solde incohérent | double entrée, contrôle nocturne « somme des lignes = soldes » |
| Faux webhook | HMAC vérifié + double contrôle `paiement-verify` |
| Fuite du `client_secret` | variable d'environnement Railway uniquement |
| Vol de compte | Argon2, verrouillage, OTP si actif, alerte sur changement de numéro de retrait |
| Abus d'un admin | rôles séparés, TOTP staff, double validation, audit append-only chaîné |
| Multi-comptes | un compte par téléphone, rapprochement appareils / numéros de retrait |

Données personnelles : pièces KYC et dossiers du Fonds en stockage privé (URL signées courtes) ; gagnants affichés par code masqué et département. Jeu responsable : « 18 ans et plus », plafond de billets, page dédiée, auto-exclusion temporaire.

## 12. CI/CD et déploiement Railway

- Monorepo : `backend/` (Django) et `mobile/` (Flutter, lot 6).
- `develop` → environnement démo, `main` → production ; PR relue obligatoire vers `main`.
- CI GitHub Actions (`.github/workflows/backend-ci.yml`) : ruff, `pip check`, `makemigrations --check`, `check --deploy`, pytest + couverture ≥ 85 %, pip-audit informatif.
- Déploiement : intégration GitHub de Railway (auto-deploy de la branche, option « Wait for CI »), migrations en pre-deploy, collectstatic au build, `/health/` en healthcheck.
- Un projet Railway par opérateur, même code, variables d'environnement propres.
- Exploitation : sauvegarde quotidienne PostgreSQL vers R2 (30 jours), Sentry, alertes (Celery, tirage non exécuté, solde marchand bas, écart comptable).

## 13. Plan de livraison

1. **Fondations** — dépôt, CI/CD, Railway, i18n, `SiteSettings`, pages, audit, `/health/`.
2. **Comptes et wallet** — inscription, OTP, rôles, TOTP staff, registre double entrée, fondations KYC.
3. **Paiements PlopPlop** — dépôts, retour, webhooks, réconciliation, file de retraits, adaptateur démo.
4. **Tirages en ligne** — modèles et instances, commandes et billets, clôture, seuils, moteur drand, gains, ventilation, annulation.
5. **Tirage physique** — listes PDF, saisie et validation, PV et vidéo, chèques.
6. **App Flutter** — écrans joueur, WebView, push, flavors, mise à jour forcée.
7. **Fonds, sponsors et impact**.
8. **Recette et pilote** — sécurité, charge, tirages de démonstration, guide admin, bascule production.

## 14. Points ouverts

- Taux par défaut de la répartition des recettes.
- Prix du billet et gains par défaut du premier tirage pilote.
- PlopPlop : levée du délai de 120 s, configuration de la `webhook_url`, compte de test, grille de frais par méthode.
- Paiement par carte (converti en USD) : activé ou non au lancement.
- Twilio : coût des SMS vers Haïti, type d'expéditeur.
- Contenu juridique : CGU, Règlement, confidentialité, jeu responsable.
- Autorisation réglementaire et propriété des comptes (Transversal).
- Validation de drand comme source publique d'aléa.
