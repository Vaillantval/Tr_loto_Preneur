// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get acceptTerms =>
      'I accept the terms and conditions and the game rules.';

  @override
  String get addFile => 'Add a file';

  @override
  String addPhotos(int count) {
    return 'Add photos ($count/5)';
  }

  @override
  String ageMinimum(int age) {
    return 'You must be at least $age years old.';
  }

  @override
  String get allDepartments => 'All';

  @override
  String get allSectors => 'All sectors';

  @override
  String get amount => 'Amount';

  @override
  String get amountGranted => 'Granted amount';

  @override
  String get amountHtg => 'Amount';

  @override
  String get amountInvalid => 'Invalid amount.';

  @override
  String get amountRequested => 'Requested amount';

  @override
  String get apply => 'Apply';

  @override
  String get backHome => 'Back to home';

  @override
  String get birthDate => 'Date of birth';

  @override
  String get budgetTotal => 'Total project budget';

  @override
  String buyFor(String amount) {
    return 'Buy for $amount';
  }

  @override
  String get buyTickets => 'Buy tickets';

  @override
  String get cancel => 'Cancel';

  @override
  String capPerProject(String amount) {
    return 'Up to $amount per project';
  }

  @override
  String get capPerProjectLabel => 'Cap per project';

  @override
  String get cardUsdNote =>
      'Card payments are converted to US dollars by PlopPlop.';

  @override
  String get channelEmail => 'Emails';

  @override
  String get channelPush => 'Push notifications';

  @override
  String get channelSms => 'SMS';

  @override
  String get checkAgain => 'Check again';

  @override
  String chequeInfo(String bank, String status) {
    return 'Cheque $bank: $status';
  }

  @override
  String claimBefore(String date) {
    return 'Claim before $date';
  }

  @override
  String get close => 'Close';

  @override
  String get closed => 'Closed';

  @override
  String get conditions => 'Eligibility conditions';

  @override
  String get configHash => 'Rules fingerprint';

  @override
  String get confirmWithdrawal => 'Confirm withdrawal';

  @override
  String get contact => 'Contact';

  @override
  String get continueToPayment => 'Continue to payment';

  @override
  String get copied => 'Copied.';

  @override
  String get copy => 'Copy';

  @override
  String get copyProof => 'Copy the full proof (JSON)';

  @override
  String countdownDays(int days, String time) {
    return '$days d $time';
  }

  @override
  String get countdownDone => 'Over';

  @override
  String get createAccount => 'Create an account';

  @override
  String get criticalAlwaysSent =>
      'Prizes, cancelled draws and failed withdrawals are always notified, whatever these settings.';

  @override
  String days(int count) {
    return '$count days';
  }

  @override
  String get demoBanner => 'DEMO — no real money is used.';

  @override
  String get department => 'Department of residence';

  @override
  String get departmentHelp =>
      'It decides which departmental draw you take part in.';

  @override
  String get departments => 'Departments';

  @override
  String get deposit => 'Deposit';

  @override
  String depositMinimum(String amount) {
    return 'Minimum deposit: $amount.';
  }

  @override
  String get disbursements => 'Payments';

  @override
  String get docBudget => 'Detailed budget';

  @override
  String get docBusinessPlan => 'Business plan';

  @override
  String get docId => 'ID document';

  @override
  String get docOther => 'Other document';

  @override
  String get docPhoto => 'Project photo';

  @override
  String get documentUploaded => 'Document added.';

  @override
  String get documents => 'Application documents';

  @override
  String get draftSaved => 'Draft saved.';

  @override
  String get drandRandomness => 'drand randomness';

  @override
  String get drandRound => 'drand round';

  @override
  String drawAt(String date) {
    return 'Draw on $date';
  }

  @override
  String get drawDate => 'Draw date';

  @override
  String get drawMethod => 'Method';

  @override
  String get drawTitle => 'Draw';

  @override
  String get edit => 'Edit';

  @override
  String get editApplication => 'Edit application';

  @override
  String get eligibilityIssues => 'Unmet conditions';

  @override
  String get emailOptional => 'Email (optional)';

  @override
  String get envelope => 'Envelope';

  @override
  String get errorGeneric => 'Something went wrong. Please try again.';

  @override
  String get errorNetwork => 'No connection. Check your network.';

  @override
  String get fees => 'Fees';

  @override
  String feesValue(String amount) {
    return 'Fees: $amount';
  }

  @override
  String get fieldRequired => 'Required field.';

  @override
  String get fileTooLarge => 'File too large (10 MB maximum).';

  @override
  String get finalSeed => 'Final seed';

  @override
  String get firstName => 'First name';

  @override
  String get forgotPassword => 'Forgot password';

  @override
  String get fundCall => 'Call for projects';

  @override
  String get fundCalls => 'Calls';

  @override
  String get fundIntro =>
      'A share of every ticket funds entrepreneurs\' projects. Anyone can apply.';

  @override
  String get fundTitle => 'LotoPreneur Fund';

  @override
  String get geoMode => 'Scope';

  @override
  String get haveAccount => 'I already have an account';

  @override
  String get history => 'History';

  @override
  String get homeNoDraw => 'No draw open right now.';

  @override
  String get homeResults => 'Latest results';

  @override
  String get homeUpcoming => 'Upcoming draws';

  @override
  String get impactDisbursed => 'paid to projects';

  @override
  String get impactFund => 'raised for the Fund';

  @override
  String get impactJobs => 'jobs reported';

  @override
  String get impactPrizes => 'in prizes paid';

  @override
  String get impactProjects => 'projects funded';

  @override
  String get impactTickets => 'tickets sold';

  @override
  String get impactTitle => 'Fund impact';

  @override
  String get insufficientBalance => 'Insufficient withdrawable balance.';

  @override
  String get jobsCreated => 'Jobs created (cumulative)';

  @override
  String get jobsExpected => 'Expected jobs';

  @override
  String get kycLevel => 'Verification level';

  @override
  String kycLevelValue(int level) {
    return 'Level $level';
  }

  @override
  String get language => 'Language';

  @override
  String get lastName => 'Last name';

  @override
  String get less => 'Less';

  @override
  String get listsHash => 'Lists fingerprint';

  @override
  String get location => 'Location';

  @override
  String get login => 'Sign in';

  @override
  String get loginRequired => 'Sign in to access this section.';

  @override
  String get logout => 'Sign out';

  @override
  String get markAllRead => 'Mark all as read';

  @override
  String get maxTickets => 'Max tickets per player';

  @override
  String get minutes => 'Official report';

  @override
  String missingAmount(String amount) {
    return 'Insufficient balance: $amount will be paid now.';
  }

  @override
  String get more => 'More';

  @override
  String get myApplication => 'My application';

  @override
  String get myApplications => 'My applications';

  @override
  String get myPrizes => 'My prizes';

  @override
  String get myTickets => 'My tickets';

  @override
  String get myWithdrawals => 'My withdrawals';

  @override
  String get navFund => 'Fund';

  @override
  String get navHome => 'Home';

  @override
  String get navProfile => 'Profile';

  @override
  String get navTickets => 'Tickets';

  @override
  String get navWallet => 'Wallet';

  @override
  String get newApplication => 'New application';

  @override
  String get newPassword => 'New password';

  @override
  String get noAccount => 'No account yet? Sign up';

  @override
  String get noApplications => 'No applications.';

  @override
  String get noCalls => 'No calls for projects at the moment.';

  @override
  String get noNotifications => 'No notifications yet.';

  @override
  String get noPrizes => 'No prizes yet.';

  @override
  String get noStories => 'No stories published yet.';

  @override
  String get noTickets => 'No tickets. Pick a draw on the home screen.';

  @override
  String get noTicketsSold => 'No tickets sold.';

  @override
  String get noTransactions => 'No transactions.';

  @override
  String get noWithdrawals => 'No withdrawals.';

  @override
  String get notificationSettingsHelp => 'Choose channels: push, email, SMS';

  @override
  String get notifications => 'Notifications';

  @override
  String get open => 'Open';

  @override
  String orderNumber(int number) {
    return 'No. $number';
  }

  @override
  String orderPaidBody(int count, String codes) {
    return '$count ticket(s) bought:\n$codes';
  }

  @override
  String get orderPaidTitle => 'Good luck!';

  @override
  String otpBody(String phone) {
    return 'Enter the code sent by SMS to +$phone.';
  }

  @override
  String get otpCode => '6-digit code';

  @override
  String get otpResend => 'Resend code';

  @override
  String otpResendIn(int seconds) {
    return 'Resend in ${seconds}s';
  }

  @override
  String get otpSent => 'Code sent.';

  @override
  String get otpTitle => 'Phone verification';

  @override
  String get password => 'Password';

  @override
  String get passwordChanged => 'Password changed. Please sign in.';

  @override
  String get passwordHelp => 'At least 8 characters.';

  @override
  String get passwordTooShort => 'At least 8 characters.';

  @override
  String get payAndBuy => 'Pay and buy';

  @override
  String get paymentChecking => 'Checking the payment…';

  @override
  String paymentConfirmed(String amount) {
    return 'Payment of $amount confirmed.';
  }

  @override
  String paymentFailed(String status) {
    return 'Payment not completed: $status.';
  }

  @override
  String get paymentMethod => 'Payment method';

  @override
  String get paymentPending =>
      'The payment is not confirmed yet. If you paid, it will be credited automatically.';

  @override
  String get paymentTitle => 'Payment';

  @override
  String get period => 'Period';

  @override
  String get phone => 'Phone';

  @override
  String get phoneHelp => '8-digit Haitian number.';

  @override
  String get phoneInvalid => 'Invalid number (8 digits).';

  @override
  String get playDepartment => 'Department played';

  @override
  String playsInResidence(String department) {
    return 'You play in your department: $department.';
  }

  @override
  String get poolLists => 'Frozen ticket lists';

  @override
  String get pools => 'Departments';

  @override
  String get prize => 'Prize';

  @override
  String prizeFixed(String amount) {
    return 'Prize: $amount';
  }

  @override
  String prizePercent(String percent) {
    return 'Prize: $percent% of sales';
  }

  @override
  String get prizeTotal => 'Prizes awarded';

  @override
  String get projectDepartment => 'Project department';

  @override
  String get projectDescription => 'Project description';

  @override
  String get projectDescriptionHelp =>
      'At least 200 characters: activity, customers, needs.';

  @override
  String get projectName => 'Project name';

  @override
  String get proofOnlineIntro =>
      'These values let anyone re-run the draw and get the same winners.';

  @override
  String get proofPhysicalIntro =>
      'Live physical draw: frozen lists, signed report and video.';

  @override
  String get proofTitle => 'Draw proof';

  @override
  String publishedOn(String date) {
    return 'Published on $date';
  }

  @override
  String get quantity => 'Number of tickets';

  @override
  String get quarterRevenue => 'Quarterly revenue';

  @override
  String queuePosition(int position) {
    return 'Queue position: $position';
  }

  @override
  String get recipientNumber => 'Receiving number';

  @override
  String get reportSent => 'Report sent. Thank you!';

  @override
  String get reportText => 'How is the project going?';

  @override
  String get requiredDocument => 'Required document';

  @override
  String get requiredDocuments => 'Required documents';

  @override
  String get resetCodeSent =>
      'A code was sent by SMS. Enter it with your new password.';

  @override
  String get resetIntro => 'Enter your number: you will receive a code by SMS.';

  @override
  String get resetPassword => 'Change password';

  @override
  String get resultsTitle => 'Results';

  @override
  String get retry => 'Retry';

  @override
  String get rules => 'Game rules';

  @override
  String get salesClose => 'Sales close';

  @override
  String get salesCloseIn => 'Closes in';

  @override
  String get saveDraft => 'Save draft';

  @override
  String get scoringGrid => 'Scoring grid';

  @override
  String get sector => 'Sector';

  @override
  String get sectorAgriculture => 'Agriculture and livestock';

  @override
  String get sectorAgrifood => 'Agri-food processing';

  @override
  String get sectorCrafts => 'Crafts';

  @override
  String get sectorEducation => 'Education and training';

  @override
  String get sectorEnergy => 'Energy';

  @override
  String get sectorOther => 'Other';

  @override
  String get sectorServices => 'Services';

  @override
  String get sectorTech => 'Technology and digital';

  @override
  String get sectorTourism => 'Tourism and food service';

  @override
  String get sectorTrade => 'Trade';

  @override
  String get sectorsLabel => 'Sectors';

  @override
  String get seeFees => 'See fees';

  @override
  String get seeMyApplication => 'See my application';

  @override
  String get seeResults => 'See results';

  @override
  String get seedCommitment => 'Seed commitment';

  @override
  String get seedSecret => 'Revealed secret seed';

  @override
  String get selfExcludedBlocked =>
      'You are self-excluded: buying tickets is blocked.';

  @override
  String selfExcludedUntil(String date) {
    return 'Self-excluded until $date';
  }

  @override
  String get selfExclusion => 'Take a break (self-exclusion)';

  @override
  String get selfExclusionDone => 'Self-exclusion enabled.';

  @override
  String get selfExclusionHelp =>
      'Blocks ticket purchases for the chosen period.';

  @override
  String get selfExclusionWarning =>
      'This cannot be undone before the period ends.';

  @override
  String get send => 'Send';

  @override
  String get sendCode => 'Get a code';

  @override
  String get sendReport => 'Send a progress report';

  @override
  String get showPassword => 'Show password';

  @override
  String get stories => 'Stories';

  @override
  String get submit => 'Submit';

  @override
  String get submitApplication => 'Submit application';

  @override
  String get submitWarning =>
      'Once submitted, the application can no longer be changed. Its eligibility is checked right away.';

  @override
  String get submittedOn => 'Submitted on';

  @override
  String get terms => 'Terms and conditions';

  @override
  String get termsRequired => 'Accept the terms to continue.';

  @override
  String ticketPrice(String amount) {
    return 'Ticket: $amount';
  }

  @override
  String get ticketPriceLabel => 'Ticket price';

  @override
  String get tickets => 'Tickets';

  @override
  String get ticketsSold => 'Tickets sold';

  @override
  String get total => 'Total';

  @override
  String get totalDebited => 'Total debited';

  @override
  String get transactions => 'Transactions';

  @override
  String get transparency => 'Transparency';

  @override
  String get transparencyBody =>
      'Rules are frozen and published when sales open; they can no longer change.';

  @override
  String updateBody(String version) {
    return 'A new version ($version) is required to continue.';
  }

  @override
  String get updateContact => 'Contact the operator to get the new version.';

  @override
  String get updateDownload => 'Download and install';

  @override
  String get updateTitle => 'Update required';

  @override
  String get useOfFunds => 'Use of funds';

  @override
  String get verify => 'Verify';

  @override
  String get video => 'Video';

  @override
  String get walletAvailable => 'Deposits';

  @override
  String get walletBalance => 'Usable balance';

  @override
  String get walletLocked => 'Locked (pending withdrawals)';

  @override
  String get walletTitle => 'LotoWallet';

  @override
  String get walletTotal => 'Total balance';

  @override
  String get walletWinnings => 'Winnings';

  @override
  String get walletWithdrawable => 'Withdrawable';

  @override
  String get watchLive => 'Watch live';

  @override
  String winnerLine(int number, String player) {
    return 'Order no. $number · player $player';
  }

  @override
  String get winners => 'Number of winners';

  @override
  String get withdraw => 'Withdraw';

  @override
  String withdrawLimits(String min, String max) {
    return 'Between $min and $max.';
  }

  @override
  String get withdrawQueueNote =>
      'Withdrawals are sent one at a time; you will be notified once the money is sent.';

  @override
  String withdrawQueued(String amount, String recipient) {
    return 'Withdrawal of $amount to $recipient queued.';
  }

  @override
  String get witnesses => 'Witnesses';
}
