# Prompts par lot

Chaque fichier est un prompt autonome à donner à un agent Claude Code, dans l'ordre. Avant de
lancer un lot, vérifier que le précédent est fusionné dans `develop` et que la CI est verte.

| Lot | Fichier | Statut |
| --- | --- | --- |
| 0 | — fondations (livré : squelette, core, audit, CI, Railway) | fait |
| 1 | [lot-1-comptes-wallet.md](lot-1-comptes-wallet.md) | fait |
| 2 | [lot-2-paiements-plopplop.md](lot-2-paiements-plopplop.md) | fait |
| 3 | [lot-3-tirages-en-ligne.md](lot-3-tirages-en-ligne.md) | fait |
| 4 | [lot-4-tirage-physique.md](lot-4-tirage-physique.md) | fait |
| 5 | [lot-5-fonds-sponsors-impact.md](lot-5-fonds-sponsors-impact.md) | fait |
| 6 | [lot-6-app-flutter.md](lot-6-app-flutter.md) | fait |
| 7 | [lot-7-notifications-exploitation.md](lot-7-notifications-exploitation.md) | fait |
| 8 | [lot-8-recette-pilote.md](lot-8-recette-pilote.md) | recette faite ([rapport](../recette.md)) ; bascule production à faire |

La numérotation diffère légèrement du plan du cahier des charges : les notifications et
l'exploitation ont leur propre lot (7) et le Fonds passe avant l'app.

## Modèle d'utilisation

```
Lis CLAUDE.md, docs/cahier-des-charges.md puis docs/phases/lot-N-....md.
Crée la branche lot-N-<sujet> depuis develop et réalise le lot. Propose d'abord un plan court
(modèles, services, endpoints, tests), puis implémente. Termine quand la définition de « fini »
du lot est remplie, et ouvre une PR vers develop.
```
