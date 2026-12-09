import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_fr.dart';
import 'app_localizations_ht.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('fr'),
    Locale('ht'),
  ];

  /// No description provided for @acceptTerms.
  ///
  /// In fr, this message translates to:
  /// **'J\'accepte les conditions générales et le règlement du jeu.'**
  String get acceptTerms;

  /// No description provided for @addFile.
  ///
  /// In fr, this message translates to:
  /// **'Ajouter un fichier'**
  String get addFile;

  /// No description provided for @addPhotos.
  ///
  /// In fr, this message translates to:
  /// **'Ajouter des photos ({count}/5)'**
  String addPhotos(int count);

  /// No description provided for @ageMinimum.
  ///
  /// In fr, this message translates to:
  /// **'Il faut avoir au moins {age} ans.'**
  String ageMinimum(int age);

  /// No description provided for @allDepartments.
  ///
  /// In fr, this message translates to:
  /// **'Tous'**
  String get allDepartments;

  /// No description provided for @allSectors.
  ///
  /// In fr, this message translates to:
  /// **'Tous les secteurs'**
  String get allSectors;

  /// No description provided for @amount.
  ///
  /// In fr, this message translates to:
  /// **'Montant'**
  String get amount;

  /// No description provided for @amountGranted.
  ///
  /// In fr, this message translates to:
  /// **'Montant accordé'**
  String get amountGranted;

  /// No description provided for @amountHtg.
  ///
  /// In fr, this message translates to:
  /// **'Montant'**
  String get amountHtg;

  /// No description provided for @amountInvalid.
  ///
  /// In fr, this message translates to:
  /// **'Montant invalide.'**
  String get amountInvalid;

  /// No description provided for @amountRequested.
  ///
  /// In fr, this message translates to:
  /// **'Montant demandé'**
  String get amountRequested;

  /// No description provided for @apply.
  ///
  /// In fr, this message translates to:
  /// **'Candidater'**
  String get apply;

  /// No description provided for @backHome.
  ///
  /// In fr, this message translates to:
  /// **'Retour à l\'accueil'**
  String get backHome;

  /// No description provided for @birthDate.
  ///
  /// In fr, this message translates to:
  /// **'Date de naissance'**
  String get birthDate;

  /// No description provided for @budgetTotal.
  ///
  /// In fr, this message translates to:
  /// **'Budget total du projet'**
  String get budgetTotal;

  /// No description provided for @buyFor.
  ///
  /// In fr, this message translates to:
  /// **'Acheter pour {amount}'**
  String buyFor(String amount);

  /// No description provided for @buyTickets.
  ///
  /// In fr, this message translates to:
  /// **'Acheter des billets'**
  String get buyTickets;

  /// No description provided for @cancel.
  ///
  /// In fr, this message translates to:
  /// **'Annuler'**
  String get cancel;

  /// No description provided for @capPerProject.
  ///
  /// In fr, this message translates to:
  /// **'Jusqu\'à {amount} par projet'**
  String capPerProject(String amount);

  /// No description provided for @capPerProjectLabel.
  ///
  /// In fr, this message translates to:
  /// **'Plafond par projet'**
  String get capPerProjectLabel;

  /// No description provided for @cardUsdNote.
  ///
  /// In fr, this message translates to:
  /// **'Le paiement par carte est converti en dollars américains par PlopPlop.'**
  String get cardUsdNote;

  /// No description provided for @channelEmail.
  ///
  /// In fr, this message translates to:
  /// **'Emails'**
  String get channelEmail;

  /// No description provided for @channelPush.
  ///
  /// In fr, this message translates to:
  /// **'Notifications push'**
  String get channelPush;

  /// No description provided for @channelSms.
  ///
  /// In fr, this message translates to:
  /// **'SMS'**
  String get channelSms;

  /// No description provided for @checkAgain.
  ///
  /// In fr, this message translates to:
  /// **'Vérifier à nouveau'**
  String get checkAgain;

  /// No description provided for @chequeInfo.
  ///
  /// In fr, this message translates to:
  /// **'Chèque {bank} : {status}'**
  String chequeInfo(String bank, String status);

  /// No description provided for @claimBefore.
  ///
  /// In fr, this message translates to:
  /// **'À réclamer avant le {date}'**
  String claimBefore(String date);

  /// No description provided for @close.
  ///
  /// In fr, this message translates to:
  /// **'Fermer'**
  String get close;

  /// No description provided for @closed.
  ///
  /// In fr, this message translates to:
  /// **'Fermé'**
  String get closed;

  /// No description provided for @conditions.
  ///
  /// In fr, this message translates to:
  /// **'Conditions d\'éligibilité'**
  String get conditions;

  /// No description provided for @configHash.
  ///
  /// In fr, this message translates to:
  /// **'Empreinte des règles'**
  String get configHash;

  /// No description provided for @confirmWithdrawal.
  ///
  /// In fr, this message translates to:
  /// **'Confirmer le retrait'**
  String get confirmWithdrawal;

  /// No description provided for @contact.
  ///
  /// In fr, this message translates to:
  /// **'Contact'**
  String get contact;

  /// No description provided for @continueToPayment.
  ///
  /// In fr, this message translates to:
  /// **'Continuer vers le paiement'**
  String get continueToPayment;

  /// No description provided for @copied.
  ///
  /// In fr, this message translates to:
  /// **'Copié.'**
  String get copied;

  /// No description provided for @copy.
  ///
  /// In fr, this message translates to:
  /// **'Copier'**
  String get copy;

  /// No description provided for @copyProof.
  ///
  /// In fr, this message translates to:
  /// **'Copier toute la preuve (JSON)'**
  String get copyProof;

  /// No description provided for @countdownDays.
  ///
  /// In fr, this message translates to:
  /// **'{days} j {time}'**
  String countdownDays(int days, String time);

  /// No description provided for @countdownDone.
  ///
  /// In fr, this message translates to:
  /// **'Terminé'**
  String get countdownDone;

  /// No description provided for @createAccount.
  ///
  /// In fr, this message translates to:
  /// **'Créer un compte'**
  String get createAccount;

  /// No description provided for @criticalAlwaysSent.
  ///
  /// In fr, this message translates to:
  /// **'Les gains, annulations de tirage et retraits échoués vous sont toujours signalés, quels que soient ces réglages.'**
  String get criticalAlwaysSent;

  /// No description provided for @days.
  ///
  /// In fr, this message translates to:
  /// **'{count} jours'**
  String days(int count);

  /// No description provided for @demoBanner.
  ///
  /// In fr, this message translates to:
  /// **'DÉMO — aucun argent réel n\'est utilisé.'**
  String get demoBanner;

  /// No description provided for @department.
  ///
  /// In fr, this message translates to:
  /// **'Département de résidence'**
  String get department;

  /// No description provided for @departmentHelp.
  ///
  /// In fr, this message translates to:
  /// **'Il détermine le tirage départemental auquel vous participez.'**
  String get departmentHelp;

  /// No description provided for @departments.
  ///
  /// In fr, this message translates to:
  /// **'Départements'**
  String get departments;

  /// No description provided for @deposit.
  ///
  /// In fr, this message translates to:
  /// **'Déposer'**
  String get deposit;

  /// No description provided for @depositMinimum.
  ///
  /// In fr, this message translates to:
  /// **'Dépôt minimum : {amount}.'**
  String depositMinimum(String amount);

  /// No description provided for @disbursements.
  ///
  /// In fr, this message translates to:
  /// **'Versements'**
  String get disbursements;

  /// No description provided for @docBudget.
  ///
  /// In fr, this message translates to:
  /// **'Budget détaillé'**
  String get docBudget;

  /// No description provided for @docBusinessPlan.
  ///
  /// In fr, this message translates to:
  /// **'Plan d\'affaires'**
  String get docBusinessPlan;

  /// No description provided for @docId.
  ///
  /// In fr, this message translates to:
  /// **'Pièce d\'identité'**
  String get docId;

  /// No description provided for @docOther.
  ///
  /// In fr, this message translates to:
  /// **'Autre pièce'**
  String get docOther;

  /// No description provided for @docPhoto.
  ///
  /// In fr, this message translates to:
  /// **'Photo du projet'**
  String get docPhoto;

  /// No description provided for @documentUploaded.
  ///
  /// In fr, this message translates to:
  /// **'Pièce ajoutée.'**
  String get documentUploaded;

  /// No description provided for @documents.
  ///
  /// In fr, this message translates to:
  /// **'Pièces du dossier'**
  String get documents;

  /// No description provided for @draftSaved.
  ///
  /// In fr, this message translates to:
  /// **'Brouillon enregistré.'**
  String get draftSaved;

  /// No description provided for @drandRandomness.
  ///
  /// In fr, this message translates to:
  /// **'Aléa drand'**
  String get drandRandomness;

  /// No description provided for @drandRound.
  ///
  /// In fr, this message translates to:
  /// **'Round drand'**
  String get drandRound;

  /// No description provided for @drawAt.
  ///
  /// In fr, this message translates to:
  /// **'Tirage le {date}'**
  String drawAt(String date);

  /// No description provided for @drawDate.
  ///
  /// In fr, this message translates to:
  /// **'Date du tirage'**
  String get drawDate;

  /// No description provided for @drawMethod.
  ///
  /// In fr, this message translates to:
  /// **'Méthode'**
  String get drawMethod;

  /// No description provided for @drawTitle.
  ///
  /// In fr, this message translates to:
  /// **'Tirage'**
  String get drawTitle;

  /// No description provided for @edit.
  ///
  /// In fr, this message translates to:
  /// **'Modifier'**
  String get edit;

  /// No description provided for @editApplication.
  ///
  /// In fr, this message translates to:
  /// **'Modifier la candidature'**
  String get editApplication;

  /// No description provided for @eligibilityIssues.
  ///
  /// In fr, this message translates to:
  /// **'Conditions non remplies'**
  String get eligibilityIssues;

  /// No description provided for @emailOptional.
  ///
  /// In fr, this message translates to:
  /// **'Email (facultatif)'**
  String get emailOptional;

  /// No description provided for @envelope.
  ///
  /// In fr, this message translates to:
  /// **'Enveloppe'**
  String get envelope;

  /// No description provided for @errorGeneric.
  ///
  /// In fr, this message translates to:
  /// **'Une erreur est survenue. Réessayez.'**
  String get errorGeneric;

  /// No description provided for @errorNetwork.
  ///
  /// In fr, this message translates to:
  /// **'Pas de connexion. Vérifiez votre réseau.'**
  String get errorNetwork;

  /// No description provided for @fees.
  ///
  /// In fr, this message translates to:
  /// **'Frais'**
  String get fees;

  /// No description provided for @feesValue.
  ///
  /// In fr, this message translates to:
  /// **'Frais : {amount}'**
  String feesValue(String amount);

  /// No description provided for @fieldRequired.
  ///
  /// In fr, this message translates to:
  /// **'Champ obligatoire.'**
  String get fieldRequired;

  /// No description provided for @fileTooLarge.
  ///
  /// In fr, this message translates to:
  /// **'Fichier trop lourd (10 Mo maximum).'**
  String get fileTooLarge;

  /// No description provided for @finalSeed.
  ///
  /// In fr, this message translates to:
  /// **'Graine finale'**
  String get finalSeed;

  /// No description provided for @firstName.
  ///
  /// In fr, this message translates to:
  /// **'Prénom'**
  String get firstName;

  /// No description provided for @forgotPassword.
  ///
  /// In fr, this message translates to:
  /// **'Mot de passe oublié'**
  String get forgotPassword;

  /// No description provided for @fundCall.
  ///
  /// In fr, this message translates to:
  /// **'Appel à projets'**
  String get fundCall;

  /// No description provided for @fundCalls.
  ///
  /// In fr, this message translates to:
  /// **'Appels'**
  String get fundCalls;

  /// No description provided for @fundIntro.
  ///
  /// In fr, this message translates to:
  /// **'Une part de chaque billet finance des projets d\'entrepreneurs. Tout le monde peut candidater.'**
  String get fundIntro;

  /// No description provided for @fundTitle.
  ///
  /// In fr, this message translates to:
  /// **'Fonds LotoPreneur'**
  String get fundTitle;

  /// No description provided for @geoMode.
  ///
  /// In fr, this message translates to:
  /// **'Portée'**
  String get geoMode;

  /// No description provided for @haveAccount.
  ///
  /// In fr, this message translates to:
  /// **'J\'ai déjà un compte'**
  String get haveAccount;

  /// No description provided for @history.
  ///
  /// In fr, this message translates to:
  /// **'Historique'**
  String get history;

  /// No description provided for @homeNoDraw.
  ///
  /// In fr, this message translates to:
  /// **'Aucun tirage ouvert pour le moment.'**
  String get homeNoDraw;

  /// No description provided for @homeResults.
  ///
  /// In fr, this message translates to:
  /// **'Derniers résultats'**
  String get homeResults;

  /// No description provided for @homeUpcoming.
  ///
  /// In fr, this message translates to:
  /// **'Prochains tirages'**
  String get homeUpcoming;

  /// No description provided for @impactDisbursed.
  ///
  /// In fr, this message translates to:
  /// **'versés aux projets'**
  String get impactDisbursed;

  /// No description provided for @impactFund.
  ///
  /// In fr, this message translates to:
  /// **'collectés pour le Fonds'**
  String get impactFund;

  /// No description provided for @impactJobs.
  ///
  /// In fr, this message translates to:
  /// **'emplois déclarés'**
  String get impactJobs;

  /// No description provided for @impactPrizes.
  ///
  /// In fr, this message translates to:
  /// **'de gains payés'**
  String get impactPrizes;

  /// No description provided for @impactProjects.
  ///
  /// In fr, this message translates to:
  /// **'projets financés'**
  String get impactProjects;

  /// No description provided for @impactTickets.
  ///
  /// In fr, this message translates to:
  /// **'billets vendus'**
  String get impactTickets;

  /// No description provided for @impactTitle.
  ///
  /// In fr, this message translates to:
  /// **'Impact du Fonds'**
  String get impactTitle;

  /// No description provided for @insufficientBalance.
  ///
  /// In fr, this message translates to:
  /// **'Solde retirable insuffisant.'**
  String get insufficientBalance;

  /// No description provided for @jobsCreated.
  ///
  /// In fr, this message translates to:
  /// **'Emplois créés (cumul)'**
  String get jobsCreated;

  /// No description provided for @jobsExpected.
  ///
  /// In fr, this message translates to:
  /// **'Emplois prévus'**
  String get jobsExpected;

  /// No description provided for @kycLevel.
  ///
  /// In fr, this message translates to:
  /// **'Niveau de vérification'**
  String get kycLevel;

  /// No description provided for @kycLevelValue.
  ///
  /// In fr, this message translates to:
  /// **'Niveau {level}'**
  String kycLevelValue(int level);

  /// No description provided for @language.
  ///
  /// In fr, this message translates to:
  /// **'Langue'**
  String get language;

  /// No description provided for @lastName.
  ///
  /// In fr, this message translates to:
  /// **'Nom'**
  String get lastName;

  /// No description provided for @less.
  ///
  /// In fr, this message translates to:
  /// **'Moins'**
  String get less;

  /// No description provided for @listsHash.
  ///
  /// In fr, this message translates to:
  /// **'Empreinte des listes'**
  String get listsHash;

  /// No description provided for @location.
  ///
  /// In fr, this message translates to:
  /// **'Lieu'**
  String get location;

  /// No description provided for @login.
  ///
  /// In fr, this message translates to:
  /// **'Se connecter'**
  String get login;

  /// No description provided for @loginRequired.
  ///
  /// In fr, this message translates to:
  /// **'Connectez-vous pour accéder à cette partie.'**
  String get loginRequired;

  /// No description provided for @logout.
  ///
  /// In fr, this message translates to:
  /// **'Se déconnecter'**
  String get logout;

  /// No description provided for @markAllRead.
  ///
  /// In fr, this message translates to:
  /// **'Tout marquer comme lu'**
  String get markAllRead;

  /// No description provided for @maxTickets.
  ///
  /// In fr, this message translates to:
  /// **'Billets max par joueur'**
  String get maxTickets;

  /// No description provided for @minutes.
  ///
  /// In fr, this message translates to:
  /// **'Procès-verbal'**
  String get minutes;

  /// No description provided for @missingAmount.
  ///
  /// In fr, this message translates to:
  /// **'Solde insuffisant : {amount} seront payés maintenant.'**
  String missingAmount(String amount);

  /// No description provided for @more.
  ///
  /// In fr, this message translates to:
  /// **'Plus'**
  String get more;

  /// No description provided for @myApplication.
  ///
  /// In fr, this message translates to:
  /// **'Ma candidature'**
  String get myApplication;

  /// No description provided for @myApplications.
  ///
  /// In fr, this message translates to:
  /// **'Mes candidatures'**
  String get myApplications;

  /// No description provided for @myPrizes.
  ///
  /// In fr, this message translates to:
  /// **'Mes gains'**
  String get myPrizes;

  /// No description provided for @myTickets.
  ///
  /// In fr, this message translates to:
  /// **'Mes billets'**
  String get myTickets;

  /// No description provided for @myWithdrawals.
  ///
  /// In fr, this message translates to:
  /// **'Mes retraits'**
  String get myWithdrawals;

  /// No description provided for @navFund.
  ///
  /// In fr, this message translates to:
  /// **'Fonds'**
  String get navFund;

  /// No description provided for @navHome.
  ///
  /// In fr, this message translates to:
  /// **'Accueil'**
  String get navHome;

  /// No description provided for @navProfile.
  ///
  /// In fr, this message translates to:
  /// **'Profil'**
  String get navProfile;

  /// No description provided for @navTickets.
  ///
  /// In fr, this message translates to:
  /// **'Billets'**
  String get navTickets;

  /// No description provided for @navWallet.
  ///
  /// In fr, this message translates to:
  /// **'Wallet'**
  String get navWallet;

  /// No description provided for @newApplication.
  ///
  /// In fr, this message translates to:
  /// **'Nouvelle candidature'**
  String get newApplication;

  /// No description provided for @newPassword.
  ///
  /// In fr, this message translates to:
  /// **'Nouveau mot de passe'**
  String get newPassword;

  /// No description provided for @noAccount.
  ///
  /// In fr, this message translates to:
  /// **'Pas encore de compte ? S\'inscrire'**
  String get noAccount;

  /// No description provided for @noApplications.
  ///
  /// In fr, this message translates to:
  /// **'Aucune candidature.'**
  String get noApplications;

  /// No description provided for @noCalls.
  ///
  /// In fr, this message translates to:
  /// **'Aucun appel à projets pour le moment.'**
  String get noCalls;

  /// No description provided for @noNotifications.
  ///
  /// In fr, this message translates to:
  /// **'Aucune notification pour le moment.'**
  String get noNotifications;

  /// No description provided for @noPrizes.
  ///
  /// In fr, this message translates to:
  /// **'Aucun gain pour l\'instant.'**
  String get noPrizes;

  /// No description provided for @noStories.
  ///
  /// In fr, this message translates to:
  /// **'Pas encore d\'histoire publiée.'**
  String get noStories;

  /// No description provided for @noTickets.
  ///
  /// In fr, this message translates to:
  /// **'Aucun billet. Choisissez un tirage sur l\'accueil.'**
  String get noTickets;

  /// No description provided for @noTicketsSold.
  ///
  /// In fr, this message translates to:
  /// **'Aucun billet vendu.'**
  String get noTicketsSold;

  /// No description provided for @noTransactions.
  ///
  /// In fr, this message translates to:
  /// **'Aucune opération.'**
  String get noTransactions;

  /// No description provided for @noWithdrawals.
  ///
  /// In fr, this message translates to:
  /// **'Aucun retrait.'**
  String get noWithdrawals;

  /// No description provided for @notificationSettingsHelp.
  ///
  /// In fr, this message translates to:
  /// **'Choisir les canaux : push, email, SMS'**
  String get notificationSettingsHelp;

  /// No description provided for @notifications.
  ///
  /// In fr, this message translates to:
  /// **'Notifications'**
  String get notifications;

  /// No description provided for @open.
  ///
  /// In fr, this message translates to:
  /// **'Ouvert'**
  String get open;

  /// No description provided for @orderNumber.
  ///
  /// In fr, this message translates to:
  /// **'N° {number}'**
  String orderNumber(int number);

  /// No description provided for @orderPaidBody.
  ///
  /// In fr, this message translates to:
  /// **'{count} billet(s) acheté(s) :\n{codes}'**
  String orderPaidBody(int count, String codes);

  /// No description provided for @orderPaidTitle.
  ///
  /// In fr, this message translates to:
  /// **'Bonne chance !'**
  String get orderPaidTitle;

  /// No description provided for @otpBody.
  ///
  /// In fr, this message translates to:
  /// **'Saisissez le code reçu par SMS au +{phone}.'**
  String otpBody(String phone);

  /// No description provided for @otpCode.
  ///
  /// In fr, this message translates to:
  /// **'Code à 6 chiffres'**
  String get otpCode;

  /// No description provided for @otpResend.
  ///
  /// In fr, this message translates to:
  /// **'Renvoyer le code'**
  String get otpResend;

  /// No description provided for @otpResendIn.
  ///
  /// In fr, this message translates to:
  /// **'Renvoyer dans {seconds} s'**
  String otpResendIn(int seconds);

  /// No description provided for @otpSent.
  ///
  /// In fr, this message translates to:
  /// **'Code envoyé.'**
  String get otpSent;

  /// No description provided for @otpTitle.
  ///
  /// In fr, this message translates to:
  /// **'Vérification du numéro'**
  String get otpTitle;

  /// No description provided for @password.
  ///
  /// In fr, this message translates to:
  /// **'Mot de passe'**
  String get password;

  /// No description provided for @passwordChanged.
  ///
  /// In fr, this message translates to:
  /// **'Mot de passe modifié. Connectez-vous.'**
  String get passwordChanged;

  /// No description provided for @passwordHelp.
  ///
  /// In fr, this message translates to:
  /// **'8 caractères minimum.'**
  String get passwordHelp;

  /// No description provided for @passwordTooShort.
  ///
  /// In fr, this message translates to:
  /// **'8 caractères minimum.'**
  String get passwordTooShort;

  /// No description provided for @payAndBuy.
  ///
  /// In fr, this message translates to:
  /// **'Payer et acheter'**
  String get payAndBuy;

  /// No description provided for @paymentChecking.
  ///
  /// In fr, this message translates to:
  /// **'Vérification du paiement…'**
  String get paymentChecking;

  /// No description provided for @paymentConfirmed.
  ///
  /// In fr, this message translates to:
  /// **'Paiement de {amount} confirmé.'**
  String paymentConfirmed(String amount);

  /// No description provided for @paymentFailed.
  ///
  /// In fr, this message translates to:
  /// **'Paiement non abouti : {status}.'**
  String paymentFailed(String status);

  /// No description provided for @paymentMethod.
  ///
  /// In fr, this message translates to:
  /// **'Moyen de paiement'**
  String get paymentMethod;

  /// No description provided for @paymentPending.
  ///
  /// In fr, this message translates to:
  /// **'Le paiement n\'est pas encore confirmé. S\'il a été fait, il sera crédité automatiquement.'**
  String get paymentPending;

  /// No description provided for @paymentTitle.
  ///
  /// In fr, this message translates to:
  /// **'Paiement'**
  String get paymentTitle;

  /// No description provided for @period.
  ///
  /// In fr, this message translates to:
  /// **'Période'**
  String get period;

  /// No description provided for @phone.
  ///
  /// In fr, this message translates to:
  /// **'Téléphone'**
  String get phone;

  /// No description provided for @phoneHelp.
  ///
  /// In fr, this message translates to:
  /// **'Numéro haïtien à 8 chiffres.'**
  String get phoneHelp;

  /// No description provided for @phoneInvalid.
  ///
  /// In fr, this message translates to:
  /// **'Numéro invalide (8 chiffres).'**
  String get phoneInvalid;

  /// No description provided for @playDepartment.
  ///
  /// In fr, this message translates to:
  /// **'Département joué'**
  String get playDepartment;

  /// No description provided for @playsInResidence.
  ///
  /// In fr, this message translates to:
  /// **'Vous jouez dans votre département : {department}.'**
  String playsInResidence(String department);

  /// No description provided for @poolLists.
  ///
  /// In fr, this message translates to:
  /// **'Listes figées des billets'**
  String get poolLists;

  /// No description provided for @pools.
  ///
  /// In fr, this message translates to:
  /// **'Départements'**
  String get pools;

  /// No description provided for @prize.
  ///
  /// In fr, this message translates to:
  /// **'Gain'**
  String get prize;

  /// No description provided for @prizeFixed.
  ///
  /// In fr, this message translates to:
  /// **'Gain : {amount}'**
  String prizeFixed(String amount);

  /// No description provided for @prizePercent.
  ///
  /// In fr, this message translates to:
  /// **'Gain : {percent} % des ventes'**
  String prizePercent(String percent);

  /// No description provided for @prizeTotal.
  ///
  /// In fr, this message translates to:
  /// **'Gains distribués'**
  String get prizeTotal;

  /// No description provided for @projectDepartment.
  ///
  /// In fr, this message translates to:
  /// **'Département du projet'**
  String get projectDepartment;

  /// No description provided for @projectDescription.
  ///
  /// In fr, this message translates to:
  /// **'Description du projet'**
  String get projectDescription;

  /// No description provided for @projectDescriptionHelp.
  ///
  /// In fr, this message translates to:
  /// **'Au moins 200 caractères : activité, clients, besoins.'**
  String get projectDescriptionHelp;

  /// No description provided for @projectName.
  ///
  /// In fr, this message translates to:
  /// **'Nom du projet'**
  String get projectName;

  /// No description provided for @proofOnlineIntro.
  ///
  /// In fr, this message translates to:
  /// **'Ces valeurs permettent à n\'importe qui de refaire le tirage et d\'obtenir les mêmes gagnants.'**
  String get proofOnlineIntro;

  /// No description provided for @proofPhysicalIntro.
  ///
  /// In fr, this message translates to:
  /// **'Tirage physique en direct : listes figées, procès-verbal signé et vidéo.'**
  String get proofPhysicalIntro;

  /// No description provided for @proofTitle.
  ///
  /// In fr, this message translates to:
  /// **'Preuve du tirage'**
  String get proofTitle;

  /// No description provided for @publishedOn.
  ///
  /// In fr, this message translates to:
  /// **'Publié le {date}'**
  String publishedOn(String date);

  /// No description provided for @quantity.
  ///
  /// In fr, this message translates to:
  /// **'Nombre de billets'**
  String get quantity;

  /// No description provided for @quarterRevenue.
  ///
  /// In fr, this message translates to:
  /// **'Chiffre d\'affaires du trimestre'**
  String get quarterRevenue;

  /// No description provided for @queuePosition.
  ///
  /// In fr, this message translates to:
  /// **'Position dans la file : {position}'**
  String queuePosition(int position);

  /// No description provided for @recipientNumber.
  ///
  /// In fr, this message translates to:
  /// **'Numéro qui reçoit l\'argent'**
  String get recipientNumber;

  /// No description provided for @reportSent.
  ///
  /// In fr, this message translates to:
  /// **'Rapport envoyé. Merci !'**
  String get reportSent;

  /// No description provided for @reportText.
  ///
  /// In fr, this message translates to:
  /// **'Où en est le projet ?'**
  String get reportText;

  /// No description provided for @requiredDocument.
  ///
  /// In fr, this message translates to:
  /// **'Pièce demandée'**
  String get requiredDocument;

  /// No description provided for @requiredDocuments.
  ///
  /// In fr, this message translates to:
  /// **'Pièces demandées'**
  String get requiredDocuments;

  /// No description provided for @resetCodeSent.
  ///
  /// In fr, this message translates to:
  /// **'Un code a été envoyé par SMS. Saisissez-le avec votre nouveau mot de passe.'**
  String get resetCodeSent;

  /// No description provided for @resetIntro.
  ///
  /// In fr, this message translates to:
  /// **'Saisissez votre numéro : vous recevrez un code par SMS.'**
  String get resetIntro;

  /// No description provided for @resetPassword.
  ///
  /// In fr, this message translates to:
  /// **'Changer le mot de passe'**
  String get resetPassword;

  /// No description provided for @resultsTitle.
  ///
  /// In fr, this message translates to:
  /// **'Résultats'**
  String get resultsTitle;

  /// No description provided for @retry.
  ///
  /// In fr, this message translates to:
  /// **'Réessayer'**
  String get retry;

  /// No description provided for @rules.
  ///
  /// In fr, this message translates to:
  /// **'Règlement du jeu'**
  String get rules;

  /// No description provided for @salesClose.
  ///
  /// In fr, this message translates to:
  /// **'Clôture des ventes'**
  String get salesClose;

  /// No description provided for @salesCloseIn.
  ///
  /// In fr, this message translates to:
  /// **'Clôture dans'**
  String get salesCloseIn;

  /// No description provided for @saveDraft.
  ///
  /// In fr, this message translates to:
  /// **'Enregistrer le brouillon'**
  String get saveDraft;

  /// No description provided for @scoringGrid.
  ///
  /// In fr, this message translates to:
  /// **'Grille de notation'**
  String get scoringGrid;

  /// No description provided for @sector.
  ///
  /// In fr, this message translates to:
  /// **'Secteur'**
  String get sector;

  /// No description provided for @sectorAgriculture.
  ///
  /// In fr, this message translates to:
  /// **'Agriculture et élevage'**
  String get sectorAgriculture;

  /// No description provided for @sectorAgrifood.
  ///
  /// In fr, this message translates to:
  /// **'Transformation agroalimentaire'**
  String get sectorAgrifood;

  /// No description provided for @sectorCrafts.
  ///
  /// In fr, this message translates to:
  /// **'Artisanat'**
  String get sectorCrafts;

  /// No description provided for @sectorEducation.
  ///
  /// In fr, this message translates to:
  /// **'Éducation et formation'**
  String get sectorEducation;

  /// No description provided for @sectorEnergy.
  ///
  /// In fr, this message translates to:
  /// **'Énergie'**
  String get sectorEnergy;

  /// No description provided for @sectorOther.
  ///
  /// In fr, this message translates to:
  /// **'Autre'**
  String get sectorOther;

  /// No description provided for @sectorServices.
  ///
  /// In fr, this message translates to:
  /// **'Services'**
  String get sectorServices;

  /// No description provided for @sectorTech.
  ///
  /// In fr, this message translates to:
  /// **'Technologie et numérique'**
  String get sectorTech;

  /// No description provided for @sectorTourism.
  ///
  /// In fr, this message translates to:
  /// **'Tourisme et restauration'**
  String get sectorTourism;

  /// No description provided for @sectorTrade.
  ///
  /// In fr, this message translates to:
  /// **'Commerce'**
  String get sectorTrade;

  /// No description provided for @sectorsLabel.
  ///
  /// In fr, this message translates to:
  /// **'Secteurs'**
  String get sectorsLabel;

  /// No description provided for @seeFees.
  ///
  /// In fr, this message translates to:
  /// **'Voir les frais'**
  String get seeFees;

  /// No description provided for @seeMyApplication.
  ///
  /// In fr, this message translates to:
  /// **'Voir ma candidature'**
  String get seeMyApplication;

  /// No description provided for @seeResults.
  ///
  /// In fr, this message translates to:
  /// **'Voir les résultats'**
  String get seeResults;

  /// No description provided for @seedCommitment.
  ///
  /// In fr, this message translates to:
  /// **'Engagement de la graine'**
  String get seedCommitment;

  /// No description provided for @seedSecret.
  ///
  /// In fr, this message translates to:
  /// **'Graine secrète révélée'**
  String get seedSecret;

  /// No description provided for @selfExcludedBlocked.
  ///
  /// In fr, this message translates to:
  /// **'Vous êtes en auto-exclusion : l\'achat de billets est bloqué.'**
  String get selfExcludedBlocked;

  /// No description provided for @selfExcludedUntil.
  ///
  /// In fr, this message translates to:
  /// **'Auto-exclusion jusqu\'au {date}'**
  String selfExcludedUntil(String date);

  /// No description provided for @selfExclusion.
  ///
  /// In fr, this message translates to:
  /// **'Faire une pause (auto-exclusion)'**
  String get selfExclusion;

  /// No description provided for @selfExclusionDone.
  ///
  /// In fr, this message translates to:
  /// **'Auto-exclusion activée.'**
  String get selfExclusionDone;

  /// No description provided for @selfExclusionHelp.
  ///
  /// In fr, this message translates to:
  /// **'Bloque l\'achat de billets pendant la durée choisie.'**
  String get selfExclusionHelp;

  /// No description provided for @selfExclusionWarning.
  ///
  /// In fr, this message translates to:
  /// **'Cette décision ne peut pas être annulée avant la fin de la période.'**
  String get selfExclusionWarning;

  /// No description provided for @send.
  ///
  /// In fr, this message translates to:
  /// **'Envoyer'**
  String get send;

  /// No description provided for @sendCode.
  ///
  /// In fr, this message translates to:
  /// **'Recevoir un code'**
  String get sendCode;

  /// No description provided for @sendReport.
  ///
  /// In fr, this message translates to:
  /// **'Envoyer un rapport d\'étape'**
  String get sendReport;

  /// No description provided for @showPassword.
  ///
  /// In fr, this message translates to:
  /// **'Afficher le mot de passe'**
  String get showPassword;

  /// No description provided for @stories.
  ///
  /// In fr, this message translates to:
  /// **'Histoires'**
  String get stories;

  /// No description provided for @submit.
  ///
  /// In fr, this message translates to:
  /// **'Soumettre'**
  String get submit;

  /// No description provided for @submitApplication.
  ///
  /// In fr, this message translates to:
  /// **'Soumettre la candidature'**
  String get submitApplication;

  /// No description provided for @submitWarning.
  ///
  /// In fr, this message translates to:
  /// **'Après la soumission, la candidature ne peut plus être modifiée. Son éligibilité est vérifiée tout de suite.'**
  String get submitWarning;

  /// No description provided for @submittedOn.
  ///
  /// In fr, this message translates to:
  /// **'Soumise le'**
  String get submittedOn;

  /// No description provided for @terms.
  ///
  /// In fr, this message translates to:
  /// **'Conditions générales'**
  String get terms;

  /// No description provided for @termsRequired.
  ///
  /// In fr, this message translates to:
  /// **'Acceptez les conditions pour continuer.'**
  String get termsRequired;

  /// No description provided for @ticketPrice.
  ///
  /// In fr, this message translates to:
  /// **'Billet : {amount}'**
  String ticketPrice(String amount);

  /// No description provided for @ticketPriceLabel.
  ///
  /// In fr, this message translates to:
  /// **'Prix du billet'**
  String get ticketPriceLabel;

  /// No description provided for @tickets.
  ///
  /// In fr, this message translates to:
  /// **'Billets'**
  String get tickets;

  /// No description provided for @ticketsSold.
  ///
  /// In fr, this message translates to:
  /// **'Billets vendus'**
  String get ticketsSold;

  /// No description provided for @total.
  ///
  /// In fr, this message translates to:
  /// **'Total'**
  String get total;

  /// No description provided for @totalDebited.
  ///
  /// In fr, this message translates to:
  /// **'Total débité'**
  String get totalDebited;

  /// No description provided for @transactions.
  ///
  /// In fr, this message translates to:
  /// **'Opérations'**
  String get transactions;

  /// No description provided for @transparency.
  ///
  /// In fr, this message translates to:
  /// **'Transparence'**
  String get transparency;

  /// No description provided for @transparencyBody.
  ///
  /// In fr, this message translates to:
  /// **'Les règles sont figées et publiées dès l\'ouverture des ventes ; elles ne peuvent plus changer.'**
  String get transparencyBody;

  /// No description provided for @updateBody.
  ///
  /// In fr, this message translates to:
  /// **'Une nouvelle version ({version}) est obligatoire pour continuer.'**
  String updateBody(String version);

  /// No description provided for @updateContact.
  ///
  /// In fr, this message translates to:
  /// **'Contactez l\'opérateur pour obtenir la nouvelle version.'**
  String get updateContact;

  /// No description provided for @updateDownload.
  ///
  /// In fr, this message translates to:
  /// **'Télécharger et installer'**
  String get updateDownload;

  /// No description provided for @updateTitle.
  ///
  /// In fr, this message translates to:
  /// **'Mise à jour nécessaire'**
  String get updateTitle;

  /// No description provided for @useOfFunds.
  ///
  /// In fr, this message translates to:
  /// **'Utilisation des fonds'**
  String get useOfFunds;

  /// No description provided for @verify.
  ///
  /// In fr, this message translates to:
  /// **'Vérifier'**
  String get verify;

  /// No description provided for @video.
  ///
  /// In fr, this message translates to:
  /// **'Vidéo'**
  String get video;

  /// No description provided for @walletAvailable.
  ///
  /// In fr, this message translates to:
  /// **'Dépôts'**
  String get walletAvailable;

  /// No description provided for @walletBalance.
  ///
  /// In fr, this message translates to:
  /// **'Solde utilisable'**
  String get walletBalance;

  /// No description provided for @walletLocked.
  ///
  /// In fr, this message translates to:
  /// **'Bloqué (retraits en cours)'**
  String get walletLocked;

  /// No description provided for @walletTitle.
  ///
  /// In fr, this message translates to:
  /// **'LotoWallet'**
  String get walletTitle;

  /// No description provided for @walletTotal.
  ///
  /// In fr, this message translates to:
  /// **'Solde total'**
  String get walletTotal;

  /// No description provided for @walletWinnings.
  ///
  /// In fr, this message translates to:
  /// **'Gains'**
  String get walletWinnings;

  /// No description provided for @walletWithdrawable.
  ///
  /// In fr, this message translates to:
  /// **'Retirable'**
  String get walletWithdrawable;

  /// No description provided for @watchLive.
  ///
  /// In fr, this message translates to:
  /// **'Suivre le direct'**
  String get watchLive;

  /// No description provided for @winnerLine.
  ///
  /// In fr, this message translates to:
  /// **'N° d\'ordre {number} · joueur {player}'**
  String winnerLine(int number, String player);

  /// No description provided for @winners.
  ///
  /// In fr, this message translates to:
  /// **'Nombre de gagnants'**
  String get winners;

  /// No description provided for @withdraw.
  ///
  /// In fr, this message translates to:
  /// **'Retirer'**
  String get withdraw;

  /// No description provided for @withdrawLimits.
  ///
  /// In fr, this message translates to:
  /// **'Entre {min} et {max}.'**
  String withdrawLimits(String min, String max);

  /// No description provided for @withdrawQueueNote.
  ///
  /// In fr, this message translates to:
  /// **'Les retraits sont envoyés un par un ; vous serez prévenu dès que l\'argent est parti.'**
  String get withdrawQueueNote;

  /// No description provided for @withdrawQueued.
  ///
  /// In fr, this message translates to:
  /// **'Retrait de {amount} vers {recipient} en file d\'attente.'**
  String withdrawQueued(String amount, String recipient);

  /// No description provided for @witnesses.
  ///
  /// In fr, this message translates to:
  /// **'Témoins'**
  String get witnesses;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'fr', 'ht'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'fr':
      return AppLocalizationsFr();
    case 'ht':
      return AppLocalizationsHt();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
