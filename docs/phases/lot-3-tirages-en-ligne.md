# Lot 3 — Tirages en ligne, billets, gains et ventilation comptable

## Contexte
Lots 0–2 livrés (comptes, wallet double entrée, dépôts/retraits PlopPlop). À réutiliser :
`wallet.services.debit_purchase / refund / credit_prize / post_entry`,
`payments.services.create_deposit` (ajouter un lien optionnel `Deposit.order` pour l'achat avec
solde insuffisant, et déclencher l'émission des billets dans `confirm_deposit`),
`@idempotent` pour `POST orders/`, `user.is_self_excluded`, `BusinessError`, `audit.record`. Référence : cahier des
charges §3.3, §4 (draws, prizes, accounting), §5.1, §5.2, §5.4, §6.1, §6.5.

## Objectif
L'admin configure un tirage (départemental ou national, gain fixe ou en pourcentage), les joueurs
achètent des billets depuis leur wallet, la clôture fige et publie la liste, le tirage en ligne
désigne les gagnants de façon vérifiable, les gains sont crédités et chaque vente est ventilée.

## Périmètre

### Modèles (`apps/draws`, `apps/prizes`, `apps/accounting`, `apps/audit`)
- `DrawTemplate` (récurrence hebdomadaire : jour, heures d'ouverture/clôture/tirage, paramètres
  par défaut) ; tâche qui crée les `Draw` à venir.
- `Draw` : tous les paramètres du §3.3, `draw_mode` (`online` / `physical` — le physique est
  finalisé au lot 4 mais le modèle le prévoit), machine à états du §4 (utiliser des transitions
  explicites dans `services.py`, chaque transition auditée), `frozen_config` (JSON) +
  `config_hash` (SHA-256 du JSON canonique) posés à l'ouverture des ventes ; plus aucune
  modification ensuite (bloquer dans `save()` et l'admin).
- `DrawPool` : un par département actif (mode départemental) ou un seul (national) ; nombre de
  gagnants, cagnotte calculée.
- `Ticket` : code public (`LP-<année>W<semaine>-<DEP>-<6 car. base32 sans ambiguïté>`), joueur,
  pool, statut, `order_number` (posé à la clôture), commande.
- `Order` (tirage, pool, quantité, montant, statut, `Idempotency-Key`), lien vers un `Deposit`
  si le solde manque (§6.1).
- `DrawSnapshot` : CSV canonique, SHA-256, PDF de la liste (WeasyPrint ou ReportLab), par pool.
- `DrawResult` : graine S (chiffrée au repos ou stockée hors base jusqu'à publication), `seed_commitment`,
  round drand, valeur drand, graine finale, gagnants ; `DrawCancellation`.
- `Approval` générique dans `apps/audit` (objet, action, demandeur, approbateur distinct, statut)
  utilisé pour l'annulation et réutilisé aux lots 4–5.
- `Prize` (billet, montant, statut, dates) ; `RevenueSplitRule` (taux par poste, somme = 100 %,
  période de validité), `SaleAllocation` (ventilation de chaque vente, écritures liées),
  `FundTopUp` (préparé pour le lot 5).

### Services
- Achat : contrôles (ventes ouvertes, plafond par joueur, auto-exclusion, département requis en
  mode départemental), débit wallet, émission des billets, ventilation selon la règle en
  vigueur — le tout atomique.
- Clôture (tâche « tick » Beat chaque minute) : numérotation 1..N par pool (tri date de paiement
  puis code), snapshot + hash + PDF, contrôle du seuil → état `decision_required` avec action
  par défaut ; actions : maintenir, reporter, basculer en national, annuler/rembourser.
- Tirage en ligne : engagement SHA-256(S) publié à l'ouverture ; à l'heure du tirage, récupère le
  round drand (`https://api.drand.sh/public/{round}`, chaîne quicknet ou mainnet — fixer et
  documenter), calcule la graine finale, sélection HMAC + échantillonnage de rejet, exclusion
  d'un même joueur gagnant dans un autre pool, ordre des pools publié. Réessais si drand
  indisponible, alerte après délai.
- Gains : montant fixe ou pourcentage, partage à parts égales, reste d'arrondi au Fonds, crédit
  wallet (`credit_prize`), expiration après `prize_claim_days` vers le Fonds (tâche nocturne).
- Annulation : `Approval` à deux admins, remboursement wallet ou report.
- Script de vérification autonome `backend/scripts/verify_draw.py` (sans Django) : à partir des
  données publiques, recalcule graine et gagnants.

### API
`GET draws/`, `GET draws/{id}/`, `GET draws/{id}/results/`, `GET draws/{id}/proof/`,
`POST orders/`, `GET orders/{id}/`, `GET tickets/`, `GET tickets/{code}/`, `GET prizes/`.

### Web et admin
Page publique des tirages (prochains, résultats, preuves téléchargeables) ; admin : création
depuis modèle, ouverture des ventes, suivi des pools, décision sur seuil, annulation (demande +
approbation), règles de ventilation.

## Définition de « fini »
- Tests : gel de la config, achat concurrent au dernier billet autorisé, ventilation exacte
  (somme = vente), clôture et numérotation déterministes, sélection reproductible (vecteurs de
  test figés), absence de biais (test statistique simple), exclusion inter-départements, parts
  égales et reste au Fonds, annulation à deux admins, expiration des gains, `verify_draw.py`
  retrouve les mêmes gagnants.
- Fuseau Port-au-Prince respecté (test autour du changement d'heure de mars et novembre).
- Couverture ≥ 95 % sur draws, prizes, accounting. CI verte, PR vers `develop`.
