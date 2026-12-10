# Guide de l'administrateur LotoPreneur

Ce guide s'adresse à l'équipe de l'opérateur qui gère la plateforme au quotidien. Le
back-office se trouve sur `https://<domaine>/gestion/`. Un résumé en kreyòl est en fin de
document.

## 1. Avant de commencer

**Connexion.** Numéro de téléphone, mot de passe, puis code à 6 chiffres de l'application
d'authentification (Google Authenticator, Microsoft Authenticator, Aegis…). Le code est
configuré une fois par le superadmin avec `python manage.py setup_totp 509XXXXXXXX`. Après
plusieurs mots de passe erronés, le compte est verrouillé : un superadmin le débloque dans
« Utilisateurs » → action « Déverrouiller les comptes sélectionnés ».

**Rôles.**

| Rôle | Peut |
| --- | --- |
| Superadmin | tout, y compris les paramètres de la plateforme et la création des comptes du staff |
| Admin | tirages, résultats, chèques, retraits, contenus ; valider les demandes d'un autre admin |
| Gestionnaire du Fonds | appels à projets, candidatures, notation, suivi des projets |
| Auditeur | consulter (registre, journal d'audit, tirages) sans rien modifier |
| Sponsor | uniquement son espace `/espace-sponsor/` |

**Double validation.** Quatre opérations exigent deux administrateurs différents : publication
des résultats d'un tirage physique, annulation d'un tirage, décaissement du Fonds et abondement
du Fonds. Le premier fait la demande ; le second ouvre « Validations à deux », relit, puis
approuve ou rejette (motif obligatoire). Le système refuse que la même personne demande et
valide. Si la demande est rejetée, l'objet revient à son état initial.

**Tout est journalisé.** Chaque action sensible est écrite dans le « Journal d'audit » avec la
valeur avant et après. Le journal ne peut être ni modifié ni effacé, et son intégrité est
contrôlée chaque nuit.

## 2. Configurer l'opérateur

1. **Identité du site** : nom commercial, logos clair et sombre, favicon, couleurs, slogan,
   coordonnées, réseaux sociaux, textes d'en-tête et de pied de page, entité juridique et
   numéro de licence. Les champs texte existent en kreyòl, français et anglais (onglets).
2. **Pages** : À propos, CGU, Règlement du jeu, Confidentialité, Jeu responsable, FAQ, Contact.
   Pour les CGU, le Règlement et la Confidentialité, chaque modification importante se publie
   par l'action « Publier une nouvelle version » : les joueurs devront l'accepter avant leur
   prochain achat.
3. **Liens de menu** du portail.
4. **Paramètres de la plateforme** (superadmin) : OTP à l'inscription, niveau KYC exigé pour
   retirer (0 au lancement), dépôt retirable ou seulement les gains, minimum et maximum de dépôt,
   plafonds de retrait (par opération et par jour), délai de réclamation des gains, minimum
   mensuel du Fonds par département, langues et moyens de paiement actifs, version minimale de
   l'application (mise à jour forcée).
5. **Règles de répartition des recettes** : pourcentages pour les gains, le Fonds, les taxes,
   l'exploitation, la réserve. Une nouvelle règle s'applique aux tirages ouverts ensuite.
6. **Règles de frais de retrait** : estimation affichée au joueur avant confirmation.

## 3. Créer un tirage

**Modèle de tirage** (recommandé pour un tirage hebdomadaire) : « Modèles de tirage » → ajouter,
renseigner les règles, le jour et l'heure. Les tirages des semaines suivantes sont générés
automatiquement.

**Tirage ponctuel** : « Tirages » → ajouter.

| Champ | Conseil |
| --- | --- |
| Mode géographique | départemental (un sous-tirage par département) ou national |
| Choix du département | résidence du joueur (recommandé) ou libre choix |
| Mode de tirage | en ligne (automatique, vérifiable) ou physique (en direct) |
| Prix du billet, type de gain | montant fixe garanti ou pourcentage des ventes |
| Nombre de gagnants | par département (départemental) ou au total (national) |
| Ventes et tirage | ouverture, clôture, puis heure du tirage, après la clôture (heure de Port-au-Prince) |
| Billets max par joueur, seuil minimum, action si le seuil n'est pas atteint | voir §4 |
| Tirage physique | lieu, lien de diffusion, huissier ou témoins, méthode |

Ensuite, action « Programmer » : les ventes s'ouvrent automatiquement à l'heure prévue (ou
action « Ouvrir les ventes maintenant »). **À l'ouverture, les règles sont figées et hachées** :
elles ne peuvent plus être modifiées. Vérifiez-les avant d'ouvrir.

La clôture, la publication des listes et le tirage en ligne sont automatiques. Si un tirage en
ligne n'est pas publié à l'heure (drand indisponible, par exemple), une alerte est envoyée aux
administrateurs.

## 4. Seuils et annulations

**Seuil non atteint.** À la clôture, un département sous le seuil passe le tirage au statut
« Décision requise ». Dans la fiche du tirage, choisissez pour chaque pool : maintenir, reporter
les billets au prochain tirage ouvert du même modèle, regrouper dans un pool national, ou
annuler et rembourser. Puis action « Appliquer les décisions de seuil ». Les joueurs concernés
sont prévenus.

**Annulation exceptionnelle** (panne, incident au tirage physique…) : sélectionner le tirage,
saisir le motif et le mode (remboursement au LotoWallet ou report au tirage suivant), action
« Demander l'annulation ». Un second administrateur valide. Un tirage publié ne peut plus être
annulé.

## 5. Tirage physique : saisir et valider les résultats

1. Après la clôture, chaque billet a un numéro d'ordre ; la liste PDF est publiée.
2. Pendant le direct, notez **tous** les numéros tirés, dans l'ordre, y compris ceux qui ne
   comptent pas.
3. Fiche du tirage → « Saisir les numéros tirés » : numéros, PV signé (PDF ou photo) et lien de
   la vidéo. Le système écarte et explique les numéros invalides (0, au-delà du nombre de
   billets, déjà tiré, joueur déjà gagnant) ; s'il manque des gagnants, il demande de continuer
   le tirage.
4. Un **second administrateur** approuve dans « Validations à deux » : résultats publiés, gains
   déclarés, gagnants prévenus.

## 6. Chèques de gains

1. « Chèques de gains » → ajouter : gain, banque, numéro de chèque (un numéro ne sert qu'une
   fois).
2. À la remise : vérifier la pièce d'identité du gagnant **en personne**, saisir son type et son
   numéro (seuls les 4 derniers chiffres sont conservés), joindre si possible une photo de la
   remise ou la décharge signée, confirmer. Le gain passe à « payé ».
3. Un gain non réclamé dans le délai est versé au Fonds du département ; le chèque non remis est
   annulé automatiquement.

## 7. Dépôts et retraits

**Dépôts.** Un dépôt n'est crédité qu'après vérification auprès de PlopPlop. En cas de doute
(« Anomalie »), action « Vérifier maintenant auprès de PlopPlop ».

**Retraits.** Les retraits partent un par un par la file PlopPlop (au moins 125 s d'écart).

| Situation | Que faire |
| --- | --- |
| Retrait « En file d'attente » depuis longtemps | normal si la file est longue ; sinon vérifier les alertes (solde marchand) |
| Alerte « Solde marchand PlopPlop insuffisant » | la file est suspendue ; réapprovisionner le compte marchand, elle reprend automatiquement à la vérification suivante (au plus 1 h) |
| Retrait « Envoyé, en attente de confirmation » | **ne jamais le renvoyer** ; action « Vérifier l'issue auprès de PlopPlop » |
| PlopPlop confirme l'échec | action « Marquer échoué après vérification » : les fonds reviennent au joueur |
| Le joueur demande d'annuler un retrait encore en file | action « Annuler » : les fonds sont débloqués |

## 8. Fonds LotoPreneur

Le déroulé complet (appels à projets, éligibilité, notation, sélection, versements par
tranches, suivi, récits, abondement mensuel, sponsors) est décrit dans le `README.md`, section
« Fonds LotoPreneur ». Points d'attention :

- chaque évaluateur déclare l'absence de conflit d'intérêts avant de noter ;
- la sélection et chaque versement demandent la validation d'un second administrateur ;
- une tranche suivante exige la justification de l'usage de la précédente ;
- un récit ne se publie qu'avec le consentement écrit signé ;
- le tableau d'impact public ne montre que des agrégats.

## 9. Application mobile

**Lien à communiquer : `https://<domaine>/app/`** (toujours le même). Il envoie un téléphone
Android vers l'APK, un iPhone vers la version iOS si elle existe, et un ordinateur vers la page
`/telecharger/` (instructions d'installation et QR code à imprimer sur les affiches).

**Publier une nouvelle version** : « Versions de l'application » → ajouter.

1. Plateforme, numéro de version (ex. `1.0.1`) et numéro de build (toujours plus grand que le
   précédent).
2. Android : déposer l'APK signé **ou** coller le lien de la release GitHub. iOS : lien App Store
   ou TestFlight.
3. Système minimum (« Android 7.0 ») et nouveautés dans les trois langues.
4. Cocher « publiée » et enregistrer. La version publiée la plus récente devient celle du lien ;
   la taille et l'empreinte SHA-256 de l'APK déposé sont calculées et affichées aux joueurs, et le
   nombre de téléchargements est compté.

Pour retirer une version défectueuse, décocher « publiée » : le lien revient à la version
publiée précédente (ou à la dernière release GitHub). Pour obliger les joueurs à mettre à jour,
relever la version minimale dans « Paramètres de la plateforme » (superadmin). N'utiliser que
des APK signés avec la clé de l'opérateur.

**Bannière du site** : « Identité du site » → Application mobile. Activée par défaut, elle
invite les visiteurs à installer l'app ; le texte peut être remplacé (trois langues). Chaque
visiteur peut la masquer 30 jours (« Plus tard »).

## 10. Contrôles quotidiens

- **Alertes d'exploitation** : écart du registre, chaîne d'audit rompue, tirage non publié,
  solde marchand bas, sauvegarde échouée, Celery muet. Chaque alerte arrive aussi par email.
- **Sauvegardes de la base** : une ligne par nuit, statut « réussie ».
- **Validations à deux** en attente.
- Avant chaque tirage : règles du tirage, contenus juridiques à jour, solde marchand suffisant
  pour les retraits attendus.

---

## Rezime an kreyòl

**Antre nan sistèm nan** : `https://<domèn>/gestion/`, nimewo telefòn, modpas, epi kòd 6 chif
aplikasyon otantifikasyon an. Si kont lan bloke, yon superadmin debloke l.

**De moun pou valide** : piblikasyon rezilta yon tiraj fizik, anilasyon yon tiraj, dekese
lajan Fon an ak abondman Fon an. Yon admin fè demann lan, yon lòt admin apwouve l nan
« Validations à deux ». Menm moun nan pa ka fè toude.

**Konfigire operatè a** : « Identité du site » (non, logo, koulè, kontak), « Pages » (kondisyon,
règleman, konfidansyalite — pibliye yon nouvo vèsyon lè gen chanjman enpòtan), « Paramètres de
la plateforme » (limit depo ak retrè, delè pou reklame gen, lang, mwayen peman).

**Kreye yon tiraj** : « Tirages » oswa « Modèles de tirage » pou chak semèn. Chwazi mòd
depatmantal oswa nasyonal, an liy oswa fizik, pri tikè a, gen yo, kantite gayan, dat vant ak
dat tiraj la. Lè vant yo louvri, règ yo **fiks**, yo pa ka chanje ankò : tcheke yo anvan.

**Sèy ak anilasyon** : si yon depatman pa rive nan sèy la, chwazi desizyon an (kenbe, repòte,
mete nan pool nasyonal, anile epi ranbouse) epi aplike l. Pou anile yon tiraj, bay rezon an;
yon dezyèm admin valide.

**Tiraj fizik** : apre emisyon an dirèk, antre **tout** nimewo ki soti yo nan lòd yo, PV siyen an
ak lyen videyo a. Yon dezyèm admin apwouve, epi rezilta yo parèt.

**Chèk** : kreye chèk la (bank, nimewo), tcheke kat idantite gayan an devan w, antre nimewo l
epi konfime remiz la. Gen ki pa reklame nan delè a ale nan Fon depatman an.

**Retrè** : yo pati youn apre lòt. Yon retrè « Envoyé, en attente de confirmation » pa janm
voye ankò : sèvi ak « Vérifier l'issue auprès de PlopPlop ». Si alèt « solde marchand
insuffisant » parèt, mete lajan sou kont machann PlopPlop la; fil la ap reprann poukont li.

**Aplikasyon mobil** : lyen pou pataje a toujou menm nan : `https://<domèn>/app/`. Pou mete
yon nouvo vèsyon, ale nan « Versions de l'application », mete nimewo vèsyon an, APK ki siyen an
oswa lyen GitHub la, sa ki nouvo yo, epi koche « publiée ». Banyè sou sit la jere nan « Identité
du site ».

**Chak jou** : gade « Alertes d'exploitation », « Sauvegardes de la base » ak « Validations à
deux ».

> Rezime sa a ta dwe relè pa yon moun ki pale kreyòl natifnatal anvan li distribye.
