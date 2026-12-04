# Lot 2 — Paiements PlopPlop : dépôts, webhooks, réconciliation, retraits

## Contexte
Lots 0 et 1 livrés. Services du wallet à utiliser (`apps/wallet/services.py`) :
`credit_deposit(user, amount, reference)`, `lock_for_withdrawal(user, amount, reference)` →
écriture de blocage, `release_lock(lock_entry, reference)`,
`settle_withdrawal(lock_entry, actual_total, reference)`, `balances(user).withdrawable`.
Contrôles déjà disponibles : `kyc.services.can_withdraw(user)`, `user.is_self_excluded`,
`PlatformSettings` (plafonds, `deposit_withdrawable`). Erreurs métier : `BusinessError`. Référence : cahier des charges §6 et
la documentation PlopPlop https://plopplop.solutionip.app/paiement-doc (v1.4+, à relire en début
de lot : endpoints, champs exacts — `refference_id` s'écrit avec deux « f »).

## Objectif
Un joueur alimente son LotoWallet par paiement PlopPlop avec redirection (web ou WebView) et
retire vers MonCash/NatCash ; aucun double crédit possible, aucune transaction oubliée.

## Périmètre

### Client PlopPlop (`apps/payments/plopplop.py`)
- Interface `PaymentGateway` avec deux implémentations : `PlopPlopGateway` (HTTP via `requests`,
  timeouts 15 s, journalisation des requêtes sans secret) et `FakeGateway` (démo/tests).
  Sélection : `FakeGateway` si `settings.IS_DEMO_ENVIRONMENT`, sinon PlopPlop.
- Variables : `PLOPPLOP_BASE_URL`, `PLOPPLOP_CLIENT_ID`, `PLOPPLOP_CLIENT_SECRET`.
- Méthodes : `create_payment(reference, amount, method)` → (`transaction_id`, `url`) ;
  `verify_payment(reference)` ; `authenticate()` ; `withdrawal_token(amount, method, recipient,
  reference)` avec signature `HMAC-SHA256("amount|method|recipient|reference|timestamp",
  client_secret)` en hex ; `withdraw(...)` ; `verify_withdrawal(reference)` ; `balance()`.
- Format des montants identique entre la signature et le corps (définir une fonction unique de
  formatage et la tester).

### Dépôts
- `Deposit` : `public_id`, joueur, montant (≥ 20 HTG), méthode, `reference` (`DEP-<uuid>`),
  `transaction_id`, statut (créé, en attente, confirmé, échoué, expiré), commande liée
  (optionnelle, lot 3), dates.
- `POST deposits/` (en-tête `Idempotency-Key` obligatoire — middleware/décorateur réutilisable
  stockant la réponse par clé et utilisateur 24 h) → `{id, payment_url}`.
- `GET deposits/{id}/` → statut ; si en attente, déclenche un `verify` synchrone limité.
- Page `/paiement/retour/` (web) : lit `refference_id`/`id_transaction`, **ne croit jamais**
  `statut`, affiche l'état réel ; c'est aussi l'URL interceptée par la WebView Flutter.
- `POST /api/v1/webhooks/plopplop/` : vérifie `X-Webhook-Signature` (`sha256=` + HMAC du corps
  brut, comparaison à temps constant), stocke `PaymentWebhookEvent` (corps brut, en-têtes utiles,
  signature valide ou non), répond 200 immédiatement, traite en tâche Celery. Événement
  `transaction.status_changed` avec `new_status=ok` → confirmer via `verify_payment` puis
  `credit_deposit` (idempotent par référence).
- Réconciliation : tâche Beat toutes les 5 min sur les dépôts en attente ; expiration à 24 h.

### Retraits
- `Withdrawal` : joueur, montant, frais estimés, frais réels, méthode (moncash/natcash),
  destinataire (509XXXXXXXX), `reference` (`WD-<uuid>`), statut (demandé, en file, envoyé,
  réussi, échoué, remboursé), position dans la file ; `WithdrawalAttempt` (chaque appel, code
  d'erreur PlopPlop, réponse).
- Grille de frais estimés paramétrable par méthode (`WithdrawalFeeRule` : taux + fixe) ; frais
  à la charge du joueur.
- `POST withdrawals/quote/` puis `POST withdrawals/` : contrôles (plafonds `PlatformSettings`,
  plafond journalier, solde retirable, `kyc.can_withdraw`, auto-exclusion), blocage montant +
  frais (`lock_for_withdrawal`), mise en file.
- File Celery `withdrawals` traitée **un par un** (worker dédié `--concurrency 1 -Q withdrawals`,
  ajouter `backend/railway.withdrawals.json`) avec 125 s minimum entre deux appels (verrou Redis)
  pour respecter le cooldown PlopPlop de 120 s par IP. Les trois étapes s'enchaînent sans délai
  (jetons de 1–2 min).
- Résultats : succès → `settle_withdrawal` avec les frais réels ; échec → `release_lock` ;
  `pending` → vérification périodique via `verify_withdrawal` ; codes `INSUFFICIENT_BALANCE`
  (alerte admin, remise en file), `DUPLICATE_REFERENCE` (vérifier avant de réessayer),
  `WITHDRAWAL_COOLDOWN` (replanifier).
- `GET api/marchand/balance` : tâche horaire + avant chaque retrait ; alerte admin si le solde
  disponible < retraits en file.
- Admin : dépôts, retraits (relancer, marquer échoué avec motif — audités), webhooks reçus.

## Définition de « fini »
- Tests avec `responses` (ou équivalent) : signature de retrait (vecteur de test calculé),
  webhook signé/non signé/rejoué, double webhook → un seul crédit, réconciliation, expiration,
  retrait succès/échec/pending/cooldown/solde insuffisant, idempotence `Idempotency-Key`.
- Mode démo bout en bout : bouton « Simuler le paiement » sur la page de retour en démo.
- Couverture ≥ 95 % sur `payments`. CI verte, PR vers `develop`.
- `.env.example` complété ; README : comment configurer `lien_retour` et `webhook_url` chez
  PlopPlop.
