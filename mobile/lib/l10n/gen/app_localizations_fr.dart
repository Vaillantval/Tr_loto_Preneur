// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for French (`fr`).
class AppLocalizationsFr extends AppLocalizations {
  AppLocalizationsFr([String locale = 'fr']) : super(locale);

  @override
  String get acceptTerms =>
      'J\'accepte les conditions générales et le règlement du jeu.';

  @override
  String get addFile => 'Ajouter un fichier';

  @override
  String addPhotos(int count) {
    return 'Ajouter des photos ($count/5)';
  }

  @override
  String ageMinimum(int age) {
    return 'Il faut avoir au moins $age ans.';
  }

  @override
  String get allDepartments => 'Tous';

  @override
  String get allSectors => 'Tous les secteurs';

  @override
  String get amount => 'Montant';

  @override
  String get amountGranted => 'Montant accordé';

  @override
  String get amountHtg => 'Montant';

  @override
  String get amountInvalid => 'Montant invalide.';

  @override
  String get amountRequested => 'Montant demandé';

  @override
  String get apply => 'Candidater';

  @override
  String get backHome => 'Retour à l\'accueil';

  @override
  String get birthDate => 'Date de naissance';

  @override
  String get budgetTotal => 'Budget total du projet';

  @override
  String buyFor(String amount) {
    return 'Acheter pour $amount';
  }

  @override
  String get buyTickets => 'Acheter des billets';

  @override
  String get cancel => 'Annuler';

  @override
  String capPerProject(String amount) {
    return 'Jusqu\'à $amount par projet';
  }

  @override
  String get capPerProjectLabel => 'Plafond par projet';

  @override
  String get cardUsdNote =>
      'Le paiement par carte est converti en dollars américains par PlopPlop.';

  @override
  String get channelEmail => 'Emails';

  @override
  String get channelPush => 'Notifications push';

  @override
  String get channelSms => 'SMS';

  @override
  String get checkAgain => 'Vérifier à nouveau';

  @override
  String chequeInfo(String bank, String status) {
    return 'Chèque $bank : $status';
  }

  @override
  String claimBefore(String date) {
    return 'À réclamer avant le $date';
  }

  @override
  String get close => 'Fermer';

  @override
  String get closed => 'Fermé';

  @override
  String get conditions => 'Conditions d\'éligibilité';

  @override
  String get configHash => 'Empreinte des règles';

  @override
  String get confirmWithdrawal => 'Confirmer le retrait';

  @override
  String get contact => 'Contact';

  @override
  String get continueToPayment => 'Continuer vers le paiement';

  @override
  String get copied => 'Copié.';

  @override
  String get copy => 'Copier';

  @override
  String get copyProof => 'Copier toute la preuve (JSON)';

  @override
  String countdownDays(int days, String time) {
    return '$days j $time';
  }

  @override
  String get countdownDone => 'Terminé';

  @override
  String get createAccount => 'Créer un compte';

  @override
  String get criticalAlwaysSent =>
      'Les gains, annulations de tirage et retraits échoués vous sont toujours signalés, quels que soient ces réglages.';

  @override
  String days(int count) {
    return '$count jours';
  }

  @override
  String get demoBanner => 'DÉMO — aucun argent réel n\'est utilisé.';

  @override
  String get department => 'Département de résidence';

  @override
  String get departmentHelp =>
      'Il détermine le tirage départemental auquel vous participez.';

  @override
  String get departments => 'Départements';

  @override
  String get deposit => 'Déposer';

  @override
  String depositMinimum(String amount) {
    return 'Dépôt minimum : $amount.';
  }

  @override
  String get disbursements => 'Versements';

  @override
  String get docBudget => 'Budget détaillé';

  @override
  String get docBusinessPlan => 'Plan d\'affaires';

  @override
  String get docId => 'Pièce d\'identité';

  @override
  String get docOther => 'Autre pièce';

  @override
  String get docPhoto => 'Photo du projet';

  @override
  String get documentUploaded => 'Pièce ajoutée.';

  @override
  String get documents => 'Pièces du dossier';

  @override
  String get draftSaved => 'Brouillon enregistré.';

  @override
  String get drandRandomness => 'Aléa drand';

  @override
  String get drandRound => 'Round drand';

  @override
  String drawAt(String date) {
    return 'Tirage le $date';
  }

  @override
  String get drawDate => 'Date du tirage';

  @override
  String get drawMethod => 'Méthode';

  @override
  String get drawTitle => 'Tirage';

  @override
  String get edit => 'Modifier';

  @override
  String get editApplication => 'Modifier la candidature';

  @override
  String get eligibilityIssues => 'Conditions non remplies';

  @override
  String get emailOptional => 'Email (facultatif)';

  @override
  String get envelope => 'Enveloppe';

  @override
  String get errorGeneric => 'Une erreur est survenue. Réessayez.';

  @override
  String get errorNetwork => 'Pas de connexion. Vérifiez votre réseau.';

  @override
  String get fees => 'Frais';

  @override
  String feesValue(String amount) {
    return 'Frais : $amount';
  }

  @override
  String get fieldRequired => 'Champ obligatoire.';

  @override
  String get fileTooLarge => 'Fichier trop lourd (10 Mo maximum).';

  @override
  String get finalSeed => 'Graine finale';

  @override
  String get firstName => 'Prénom';

  @override
  String get forgotPassword => 'Mot de passe oublié';

  @override
  String get fundCall => 'Appel à projets';

  @override
  String get fundCalls => 'Appels';

  @override
  String get fundIntro =>
      'Une part de chaque billet finance des projets d\'entrepreneurs. Tout le monde peut candidater.';

  @override
  String get fundTitle => 'Fonds LotoPreneur';

  @override
  String get geoMode => 'Portée';

  @override
  String get haveAccount => 'J\'ai déjà un compte';

  @override
  String get history => 'Historique';

  @override
  String get homeNoDraw => 'Aucun tirage ouvert pour le moment.';

  @override
  String get homeResults => 'Derniers résultats';

  @override
  String get homeUpcoming => 'Prochains tirages';

  @override
  String get impactDisbursed => 'versés aux projets';

  @override
  String get impactFund => 'collectés pour le Fonds';

  @override
  String get impactJobs => 'emplois déclarés';

  @override
  String get impactPrizes => 'de gains payés';

  @override
  String get impactProjects => 'projets financés';

  @override
  String get impactTickets => 'billets vendus';

  @override
  String get impactTitle => 'Impact du Fonds';

  @override
  String get insufficientBalance => 'Solde retirable insuffisant.';

  @override
  String get jobsCreated => 'Emplois créés (cumul)';

  @override
  String get jobsExpected => 'Emplois prévus';

  @override
  String get kycLevel => 'Niveau de vérification';

  @override
  String kycLevelValue(int level) {
    return 'Niveau $level';
  }

  @override
  String get language => 'Langue';

  @override
  String get lastName => 'Nom';

  @override
  String get less => 'Moins';

  @override
  String get listsHash => 'Empreinte des listes';

  @override
  String get location => 'Lieu';

  @override
  String get login => 'Se connecter';

  @override
  String get loginRequired => 'Connectez-vous pour accéder à cette partie.';

  @override
  String get logout => 'Se déconnecter';

  @override
  String get markAllRead => 'Tout marquer comme lu';

  @override
  String get maxTickets => 'Billets max par joueur';

  @override
  String get minutes => 'Procès-verbal';

  @override
  String missingAmount(String amount) {
    return 'Solde insuffisant : $amount seront payés maintenant.';
  }

  @override
  String get more => 'Plus';

  @override
  String get myApplication => 'Ma candidature';

  @override
  String get myApplications => 'Mes candidatures';

  @override
  String get myPrizes => 'Mes gains';

  @override
  String get myTickets => 'Mes billets';

  @override
  String get myWithdrawals => 'Mes retraits';

  @override
  String get navFund => 'Fonds';

  @override
  String get navHome => 'Accueil';

  @override
  String get navProfile => 'Profil';

  @override
  String get navTickets => 'Billets';

  @override
  String get navWallet => 'Wallet';

  @override
  String get newApplication => 'Nouvelle candidature';

  @override
  String get newPassword => 'Nouveau mot de passe';

  @override
  String get noAccount => 'Pas encore de compte ? S\'inscrire';

  @override
  String get noApplications => 'Aucune candidature.';

  @override
  String get noCalls => 'Aucun appel à projets pour le moment.';

  @override
  String get noNotifications => 'Aucune notification pour le moment.';

  @override
  String get noPrizes => 'Aucun gain pour l\'instant.';

  @override
  String get noStories => 'Pas encore d\'histoire publiée.';

  @override
  String get noTickets => 'Aucun billet. Choisissez un tirage sur l\'accueil.';

  @override
  String get noTicketsSold => 'Aucun billet vendu.';

  @override
  String get noTransactions => 'Aucune opération.';

  @override
  String get noWithdrawals => 'Aucun retrait.';

  @override
  String get notificationSettingsHelp =>
      'Choisir les canaux : push, email, SMS';

  @override
  String get notifications => 'Notifications';

  @override
  String get open => 'Ouvert';

  @override
  String orderNumber(int number) {
    return 'N° $number';
  }

  @override
  String orderPaidBody(int count, String codes) {
    return '$count billet(s) acheté(s) :\n$codes';
  }

  @override
  String get orderPaidTitle => 'Bonne chance !';

  @override
  String otpBody(String phone) {
    return 'Saisissez le code reçu par SMS au +$phone.';
  }

  @override
  String get otpCode => 'Code à 6 chiffres';

  @override
  String get otpResend => 'Renvoyer le code';

  @override
  String otpResendIn(int seconds) {
    return 'Renvoyer dans $seconds s';
  }

  @override
  String get otpSent => 'Code envoyé.';

  @override
  String get otpTitle => 'Vérification du numéro';

  @override
  String get password => 'Mot de passe';

  @override
  String get passwordChanged => 'Mot de passe modifié. Connectez-vous.';

  @override
  String get passwordHelp => '8 caractères minimum.';

  @override
  String get passwordTooShort => '8 caractères minimum.';

  @override
  String get payAndBuy => 'Payer et acheter';

  @override
  String get paymentChecking => 'Vérification du paiement…';

  @override
  String paymentConfirmed(String amount) {
    return 'Paiement de $amount confirmé.';
  }

  @override
  String paymentFailed(String status) {
    return 'Paiement non abouti : $status.';
  }

  @override
  String get paymentMethod => 'Moyen de paiement';

  @override
  String get paymentPending =>
      'Le paiement n\'est pas encore confirmé. S\'il a été fait, il sera crédité automatiquement.';

  @override
  String get paymentTitle => 'Paiement';

  @override
  String get period => 'Période';

  @override
  String get phone => 'Téléphone';

  @override
  String get phoneHelp => 'Numéro haïtien à 8 chiffres.';

  @override
  String get phoneInvalid => 'Numéro invalide (8 chiffres).';

  @override
  String get playDepartment => 'Département joué';

  @override
  String playsInResidence(String department) {
    return 'Vous jouez dans votre département : $department.';
  }

  @override
  String get poolLists => 'Listes figées des billets';

  @override
  String get pools => 'Départements';

  @override
  String get prize => 'Gain';

  @override
  String prizeFixed(String amount) {
    return 'Gain : $amount';
  }

  @override
  String prizePercent(String percent) {
    return 'Gain : $percent % des ventes';
  }

  @override
  String get prizeTotal => 'Gains distribués';

  @override
  String get projectDepartment => 'Département du projet';

  @override
  String get projectDescription => 'Description du projet';

  @override
  String get projectDescriptionHelp =>
      'Au moins 200 caractères : activité, clients, besoins.';

  @override
  String get projectName => 'Nom du projet';

  @override
  String get proofOnlineIntro =>
      'Ces valeurs permettent à n\'importe qui de refaire le tirage et d\'obtenir les mêmes gagnants.';

  @override
  String get proofPhysicalIntro =>
      'Tirage physique en direct : listes figées, procès-verbal signé et vidéo.';

  @override
  String get proofTitle => 'Preuve du tirage';

  @override
  String publishedOn(String date) {
    return 'Publié le $date';
  }

  @override
  String get quantity => 'Nombre de billets';

  @override
  String get quarterRevenue => 'Chiffre d\'affaires du trimestre';

  @override
  String queuePosition(int position) {
    return 'Position dans la file : $position';
  }

  @override
  String get recipientNumber => 'Numéro qui reçoit l\'argent';

  @override
  String get reportSent => 'Rapport envoyé. Merci !';

  @override
  String get reportText => 'Où en est le projet ?';

  @override
  String get requiredDocument => 'Pièce demandée';

  @override
  String get requiredDocuments => 'Pièces demandées';

  @override
  String get resetCodeSent =>
      'Un code a été envoyé par SMS. Saisissez-le avec votre nouveau mot de passe.';

  @override
  String get resetIntro =>
      'Saisissez votre numéro : vous recevrez un code par SMS.';

  @override
  String get resetPassword => 'Changer le mot de passe';

  @override
  String get resultsTitle => 'Résultats';

  @override
  String get retry => 'Réessayer';

  @override
  String get rules => 'Règlement du jeu';

  @override
  String get salesClose => 'Clôture des ventes';

  @override
  String get salesCloseIn => 'Clôture dans';

  @override
  String get saveDraft => 'Enregistrer le brouillon';

  @override
  String get scoringGrid => 'Grille de notation';

  @override
  String get sector => 'Secteur';

  @override
  String get sectorAgriculture => 'Agriculture et élevage';

  @override
  String get sectorAgrifood => 'Transformation agroalimentaire';

  @override
  String get sectorCrafts => 'Artisanat';

  @override
  String get sectorEducation => 'Éducation et formation';

  @override
  String get sectorEnergy => 'Énergie';

  @override
  String get sectorOther => 'Autre';

  @override
  String get sectorServices => 'Services';

  @override
  String get sectorTech => 'Technologie et numérique';

  @override
  String get sectorTourism => 'Tourisme et restauration';

  @override
  String get sectorTrade => 'Commerce';

  @override
  String get sectorsLabel => 'Secteurs';

  @override
  String get seeFees => 'Voir les frais';

  @override
  String get seeMyApplication => 'Voir ma candidature';

  @override
  String get seeResults => 'Voir les résultats';

  @override
  String get seedCommitment => 'Engagement de la graine';

  @override
  String get seedSecret => 'Graine secrète révélée';

  @override
  String get selfExcludedBlocked =>
      'Vous êtes en auto-exclusion : l\'achat de billets est bloqué.';

  @override
  String selfExcludedUntil(String date) {
    return 'Auto-exclusion jusqu\'au $date';
  }

  @override
  String get selfExclusion => 'Faire une pause (auto-exclusion)';

  @override
  String get selfExclusionDone => 'Auto-exclusion activée.';

  @override
  String get selfExclusionHelp =>
      'Bloque l\'achat de billets pendant la durée choisie.';

  @override
  String get selfExclusionWarning =>
      'Cette décision ne peut pas être annulée avant la fin de la période.';

  @override
  String get send => 'Envoyer';

  @override
  String get sendCode => 'Recevoir un code';

  @override
  String get sendReport => 'Envoyer un rapport d\'étape';

  @override
  String get showPassword => 'Afficher le mot de passe';

  @override
  String get stories => 'Histoires';

  @override
  String get submit => 'Soumettre';

  @override
  String get submitApplication => 'Soumettre la candidature';

  @override
  String get submitWarning =>
      'Après la soumission, la candidature ne peut plus être modifiée. Son éligibilité est vérifiée tout de suite.';

  @override
  String get submittedOn => 'Soumise le';

  @override
  String get terms => 'Conditions générales';

  @override
  String get termsRequired => 'Acceptez les conditions pour continuer.';

  @override
  String ticketPrice(String amount) {
    return 'Billet : $amount';
  }

  @override
  String get ticketPriceLabel => 'Prix du billet';

  @override
  String get tickets => 'Billets';

  @override
  String get ticketsSold => 'Billets vendus';

  @override
  String get total => 'Total';

  @override
  String get totalDebited => 'Total débité';

  @override
  String get transactions => 'Opérations';

  @override
  String get transparency => 'Transparence';

  @override
  String get transparencyBody =>
      'Les règles sont figées et publiées dès l\'ouverture des ventes ; elles ne peuvent plus changer.';

  @override
  String updateBody(String version) {
    return 'Une nouvelle version ($version) est obligatoire pour continuer.';
  }

  @override
  String get updateContact =>
      'Contactez l\'opérateur pour obtenir la nouvelle version.';

  @override
  String get updateDownload => 'Télécharger et installer';

  @override
  String get updateTitle => 'Mise à jour nécessaire';

  @override
  String get useOfFunds => 'Utilisation des fonds';

  @override
  String get verify => 'Vérifier';

  @override
  String get video => 'Vidéo';

  @override
  String get walletAvailable => 'Dépôts';

  @override
  String get walletBalance => 'Solde utilisable';

  @override
  String get walletLocked => 'Bloqué (retraits en cours)';

  @override
  String get walletTitle => 'LotoWallet';

  @override
  String get walletTotal => 'Solde total';

  @override
  String get walletWinnings => 'Gains';

  @override
  String get walletWithdrawable => 'Retirable';

  @override
  String get watchLive => 'Suivre le direct';

  @override
  String winnerLine(int number, String player) {
    return 'N° d\'ordre $number · joueur $player';
  }

  @override
  String get winners => 'Nombre de gagnants';

  @override
  String get withdraw => 'Retirer';

  @override
  String withdrawLimits(String min, String max) {
    return 'Entre $min et $max.';
  }

  @override
  String get withdrawQueueNote =>
      'Les retraits sont envoyés un par un ; vous serez prévenu dès que l\'argent est parti.';

  @override
  String withdrawQueued(String amount, String recipient) {
    return 'Retrait de $amount vers $recipient en file d\'attente.';
  }

  @override
  String get witnesses => 'Témoins';
}
