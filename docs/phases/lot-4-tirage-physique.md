# Lot 4 — Tirage physique en direct et paiement par chèque

## Contexte
Lot 3 livré. Déjà en place : champs du tirage physique sur `Draw` (`location`,
`broadcast_url`, `witnesses`, `physical_method`), clôture commune (`close_sales` : numéros
d'ordre, `DrawSnapshot` CSV + SHA-256 + PDF), statut `pending_validation`, double validation
générique (`apps.audit.approvals` : `@register("…")`, `request_approval`, `approve`),
`prizes.services.award_pool(draw, pool, tickets, total, credit=False)` qui crée des gains
« déclarés », et `expire_unclaimed()` (gains déclarés expirés → Fonds du département).
Un tirage physique clôturé reste à l'état `closed` : rien ne le tire automatiquement. Référence : cahier
des charges §5.3 et §4 (`PhysicalDrawRecord`, `PrizeCheque`).

## Objectif
L'admin planifie un tirage physique en un lieu et à une date fixés, publie la liste numérotée avant
le direct, saisit les résultats qu'un second admin valide, et suit le paiement des gains par
chèque jusqu'à la remise.

## Périmètre
- Champs du tirage physique : lieu, date/heure, lien de diffusion (TV, Facebook, YouTube…),
  huissier/témoins, méthode (« boules 0–9 par position » par défaut, texte libre possible).
- Après la clôture (lot 3) : chaque joueur voit son numéro d'ordre (API `tickets/` et web) ;
  PDF de la liste et empreinte publiés ; rappel envoyé avant le direct (hook pour le lot 7).
- Aide à la saisie : pour un pool de N billets, l'écran indique le nombre de chiffres à tirer et
  valide chaque numéro (≠ 0, ≤ N, pas déjà sorti, joueur non déjà gagnant) ; l'admin peut saisir
  les numéros rejetés pour traçabilité.
- `PhysicalDrawRecord` : numéros tirés (dans l'ordre, y compris rejetés), PV signé (fichier,
  stockage privé puis copie publique après validation), vidéo (lien ou fichier), saisi par,
  validé par (doit différer), dates. Validation via `Approval`.
- Publication des résultats : mêmes écrans/API que le lot 3, avec PV et vidéo dans la preuve.
- Gains physiques : pas de crédit wallet ; `PrizeCheque` (banque, numéro, montant, date
  d'émission, émis par), puis remise (date, pièce d'identité vérifiée — type et numéro masqué,
  photo ou signature, remis par). Écritures comptables : provision prix → compte « chèques à
  payer » → sortie banque (compte `bank` à ajouter).
- Expiration : un chèque non retiré dans `prize_claim_days` → gain versé au Fonds (même logique
  que le lot 3).
- Admin dédié et audit de chaque étape.

## Définition de « fini »
- Tests : saisie avec numéros invalides, validation par le même admin refusée, gagnant en double
  inter-départements rejeté, cycle chèque complet, expiration, écritures équilibrées.
- Page publique d'un tirage physique (lieu, diffusion, liste, résultats, PV).
- CI verte, PR vers `develop`.
