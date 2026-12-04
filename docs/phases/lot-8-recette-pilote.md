# Lot 8 — Recette, sécurité et pilote

## Contexte
Toutes les fonctionnalités sont livrées en démo. Référence : cahier des charges §11–§14.

## Objectif
Valider que la plateforme est sûre, juste et exploitable avant la mise en production chez le
premier opérateur.

## Périmètre
- Revue de sécurité : OWASP ASVS niveau 2 sur l'API et le back-office (authentification,
  autorisations par rôle, IDOR sur toutes les ressources par `public_id`, injection, upload de
  fichiers, en-têtes, CSRF, throttling), revue des secrets, `pip-audit` sans alerte critique.
- Test de charge à la clôture (Locust) : 2 000 achats dans les 5 dernières minutes, clôture en
  moins de 60 s, aucune incohérence comptable.
- Tirages de démonstration complets (en ligne et physique) avec un tiers qui vérifie le tirage
  en ligne avec `verify_draw.py`.
- Guide administrateur (FR, et résumé en kreyòl) : configurer l'opérateur, créer un tirage,
  gérer seuils et annulations, valider des résultats, chèques, Fonds, retraits bloqués.
- Procédure de mise en production : variables Railway, `lien_retour` et `webhook_url` chez
  PlopPlop, domaine, création du superadmin, contenus juridiques publiés, sauvegardes vérifiées
  (restauration testée).
- Correction des anomalies trouvées.

## Définition de « fini »
- Rapport de recette dans `docs/recette.md` (tests faits, résultats, anomalies et corrections).
- Points ouverts du cahier des charges (§14) tous tranchés.
- Fusion `develop` → `main` et déploiement production validé (`/health/` vert, tirage pilote).
