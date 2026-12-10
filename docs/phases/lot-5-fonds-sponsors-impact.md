# Lot 5 — Fonds LotoPreneur, sponsors et impact

## Contexte
Lots 0–4 livrés. Le Fonds est déjà alimenté dans le registre, par sous-compte
`fund:<code département>` ou `fund:national` (`apps.accounting.services.fund_account`) : part
des ventes, restes d'arrondi des gains, gains expirés. Double validation générique :
`apps.audit.approvals` (`@register`, `request_approval`, `approve`). Retraits PlopPlop : le
modèle `Withdrawal` a un champ `purpose` (« fund » pour les décaissements) et passe par la file
`withdrawals` ; créer un service dédié qui débite le sous-compte du Fonds au lieu d'un wallet
joueur. `FundTopUp` n'existe pas encore : à créer dans `apps/accounting` (le compte
`operator_contributions` sert déjà de contrepartie aux compléments de provision). Référence : cahier des charges §7.

## Objectif
Le Fonds est piloté de bout en bout : appels à projets ouverts à tous, éligibilité configurable,
notation, sélection validée, décaissements PlopPlop, suivi, Histoires, portail sponsors et
tableau de bord public d'impact.

## Périmètre
- Soldes du Fonds par département (sous-comptes `fund:<DEP>` et `fund:national`) et minimum
  mensuel garanti : tâche de fin de mois qui calcule l'écart et crée une proposition de
  `FundTopUp` (source : opérateur ou sponsor) à faire approuver par deux admins.
- `FundCall` : départements, période, enveloppe, plafond par projet, secteurs, pièces demandées,
  grille. `EligibilityRule` : une règle par condition du §7.2, activable et paramétrée
  (âge min, compte vérifié = téléphone vérifié ou KYC ≥ n, résidence, secteur, carence en mois,
  plafond, exclusion employés/proches via une liste de numéros/identités, dossier minimum).
  Moteur d'éligibilité qui renvoie la liste des règles échouées (affichée au candidat).
- `Application` (machine à états du §4), pièces jointes sur le stockage privé, brouillon
  enregistrable, soumission.
- Notation : `ScoringGrid` (critères pondérés), `Score` par évaluateur ; classement calculé ;
  conflit d'intérêts (un évaluateur ne note pas un proche — case à cocher déclarative).
- `Selection` validée par `Approval` ; publication.
- `Disbursement` en tranches : approbation à deux, exécution par la file de retraits du lot 2
  (référence `FD-<uuid>`), justificatifs.
- `ProjectFollowUp` : rapports d'étape (texte, photos, indicateurs emplois/CA), visites, clôture.
- `Story` : récit, photos, consentement écrit (fichier + date), publication.
- `apps/sponsors` : `Sponsor` (compte rôle sponsor, logo, niveau), `Sponsorship`,
  `SponsorContribution` (montant, affectation, écriture comptable) ; portail web sponsor.
- `apps/impact` : `ImpactSnapshot` nocturne + page publique + `GET impact/` ; rapport de
  transparence mensuel PDF.
- API mobile du §9 (Fonds, Impact).

## Définition de « fini »
- Tests : chaque règle d'éligibilité, transitions de candidature, classement pondéré, sélection
  et décaissement à deux admins, abondement fin de mois, snapshot d'impact sans donnée
  personnelle.
- Admin et pages publiques traduites ht/fr/en. CI verte, PR vers `develop`.
