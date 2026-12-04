# Lot 1 — Comptes, rôles, OTP, KYC (fondations) et LotoWallet

## Contexte
Le lot 0 a livré le squelette : `apps/core` (SiteSettings, PlatformSettings, Page/PageVersion,
Department, MenuLink, API config/pages/departments), `apps/audit` (journal chaîné, `record()`),
`apps/accounts.User` minimal (téléphone 509XXXXXXXX = identifiant, `public_id` UUID,
`department`, `preferred_language`, `phone_verified_at`). Référence : cahier des charges §3.2,
§4, §6.5, §8, §9.

## Objectif
Un joueur peut s'inscrire, vérifier son téléphone (si l'OTP est activé), se connecter en JWT,
accepter les CGU/Règlement en vigueur, et possède un LotoWallet dont le solde est calculé à
partir d'un registre en double entrée.

## Périmètre

### accounts
- `Role` : utiliser les groupes Django avec des permissions nommées (`superadmin`, `admin`,
  `auditor`, `fund_manager`, `sponsor`, `player`) créés par migration de données ; helpers
  `user.has_role("admin")`.
- `OTPChallenge` : finalité (`register`, `password_reset`, `withdrawal`), téléphone, statut,
  tentatives (max 5), expiration 10 min, identifiant fournisseur.
- Interface `SmsProvider` (`apps/accounts/sms.py`) : `TwilioVerifyProvider` (API Twilio Verify via
  `requests`, clés en variables d'environnement `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`,
  `TWILIO_VERIFY_SERVICE_SID`) et `ConsoleSmsProvider` (démo/tests : code `000000` accepté et
  journalisé). Choix via `SMS_PROVIDER` en settings ; en démo, toujours le provider console.
- `TermsAcceptance` (utilisateur, `PageVersion`, date, IP). L'inscription exige l'acceptation des
  versions en vigueur des pages `terms` et `rules` si elles sont publiées.
- `Device` (utilisateur, identifiant appareil, plateforme, dernière connexion) — préparé pour la
  détection multi-comptes.
- Verrouillage après 5 échecs de connexion (15 min), journalisé.
- Auto-exclusion temporaire (`self_excluded_until`) : empêche l'achat de billets (vérifié au lot 3).
- TOTP pour le staff : `django-otp` + `qrcode`, obligatoire pour accéder à `/gestion/`.
- Validation : âge ≥ 18 ans déclaré, téléphone unique normalisé.

### API (cf. §9)
`auth/register/`, `auth/otp/send/`, `auth/otp/verify/`, `auth/login/` (téléphone + mot de passe ;
renvoie access/refresh), `auth/refresh/`, `auth/logout/` (blacklist du refresh),
`auth/password/reset/`, `auth/password/reset/confirm/`, `GET/PATCH me/`, `POST me/terms/accept/`.
Throttles `auth` et `otp` déjà définis dans les settings. Si `otp_required` est actif, le compte
reste inactif (`is_active=False`) jusqu'à la vérification.

### kyc (fondations, non exigées au lancement)
`KYCProfile` (niveau 0–2, statut), `KYCDocument` (type CIN/NIF/selfie, fichier sur le stockage
**`private`**, statut), `KYCReview` (relecteur, décision, motif). Endpoints `GET/POST me/kyc/`,
file de revue dans l'admin. Le niveau exigé pour retirer vient de
`PlatformSettings.kyc_level_required_for_withdrawal` (0 par défaut) ; exposer un service
`kyc.services.can_withdraw(user) -> bool`.

### wallet (double entrée)
- `LedgerAccount` : code unique, type (actif, passif, produit, charge), propriétaire optionnel
  (joueur), devise HTG. Comptes système créés par migration : `plopplop_receivable`,
  `plopplop_payable`, `draw_sales`, `prize_provision`, `fund`, `taxes`, `payment_fees`,
  `operations`, `reserve`, `topup_source`.
- `Wallet` (un par joueur) = deux sous-comptes : `available` et `locked` (fonds bloqués pendant
  un retrait). On distingue aussi le solde **retirable** (gains + dépôts si
  `deposit_withdrawable`) : suivre la part « gains » avec un compte `winnings` dédié.
- `LedgerEntry` (opération, référence unique, type, métadonnées) + `LedgerLine` (compte, débit,
  crédit). Invariant vérifié en base : somme des débits = somme des crédits par écriture.
- Service unique `wallet.services.post_entry(kind, reference, lines, metadata)` atomique et
  idempotent (même référence → même écriture, pas de doublon) ; soldes calculés par agrégat,
  avec verrou `select_for_update` sur les comptes concernés.
- Fonctions : `credit_deposit`, `debit_purchase`, `lock_for_withdrawal`, `release_lock`,
  `settle_withdrawal`, `credit_prize`, `refund` — utilisées par les lots suivants.
- Commande `check_ledger` (somme des lignes = soldes, écritures équilibrées), planifiée chaque
  nuit dans Celery Beat, alerte si écart.
- API : `GET wallet/` (total, disponible, retirable, bloqué), `GET wallet/transactions/`
  (pagination curseur).

## Hors périmètre
Dépôts et retraits réels (lot 2), billets (lot 3), notifications push/email (lot 7).

## Définition de « fini »
- Tests : inscription avec et sans OTP, verrouillage, refresh/logout, acceptation des CGU,
  idempotence de `post_entry`, écriture déséquilibrée refusée, accès concurrents (deux débits
  simultanés ne passent jamais sous zéro), `check_ledger` détecte une ligne modifiée.
- Couverture ≥ 95 % sur `wallet`.
- Chaînes traduites en ht/fr/en, `.mo` recompilés.
- Admin : utilisateurs, rôles, KYC en revue, wallets et écritures en lecture seule.
- CI verte, PR vers `develop`.
