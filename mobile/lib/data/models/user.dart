import '../../core/api/token_storage.dart';
import 'json.dart';

class User {
  const User({
    required this.id,
    required this.phoneNumber,
    required this.firstName,
    required this.lastName,
    required this.email,
    required this.dateOfBirth,
    required this.department,
    required this.preferredLanguage,
    required this.phoneVerified,
    required this.termsUpToDate,
    required this.kycLevel,
    required this.selfExcludedUntil,
  });

  factory User.fromJson(Json json) => User(
    id: str(json['id']),
    phoneNumber: str(json['phone_number']),
    firstName: str(json['first_name']),
    lastName: str(json['last_name']),
    email: str(json['email']),
    dateOfBirth: json['date_of_birth'] as String?,
    department: json['department'] as String?,
    preferredLanguage: str(json['preferred_language']),
    phoneVerified: json['phone_verified'] == true,
    termsUpToDate: json['terms_up_to_date'] == true,
    kycLevel: (json['kyc_level'] as num?)?.toInt() ?? 0,
    selfExcludedUntil: parseDate(json['self_excluded_until']),
  );

  final String id;
  final String phoneNumber;
  final String firstName;
  final String lastName;
  final String email;
  final String? dateOfBirth;
  final String? department;
  final String preferredLanguage;
  final bool phoneVerified;
  final bool termsUpToDate;
  final int kycLevel;
  final DateTime? selfExcludedUntil;

  String get fullName => '$firstName $lastName'.trim();

  bool get isSelfExcluded =>
      selfExcludedUntil != null && selfExcludedUntil!.isAfter(DateTime.now());
}

class AuthResult {
  const AuthResult({required this.user, required this.tokens, required this.otpRequired});

  factory AuthResult.fromJson(Json json) {
    final tokens = json['tokens'] as Json;
    return AuthResult(
      user: User.fromJson(json['user'] as Json),
      tokens: Tokens(access: str(tokens['access']), refresh: str(tokens['refresh'])),
      otpRequired: json['otp_required'] == true,
    );
  }

  final User user;
  final Tokens tokens;
  final bool otpRequired;
}

class KycStatus {
  const KycStatus({required this.level, required this.status, this.lastRejectionReason});

  factory KycStatus.fromJson(Json json) => KycStatus(
    level: (json['level'] as num?)?.toInt() ?? 0,
    status: str(json['status']),
    lastRejectionReason: json['last_rejection_reason'] as String?,
  );

  final int level;
  final String status;
  final String? lastRejectionReason;
}

class PageSummary {
  const PageSummary({required this.slug, required this.kind, required this.title});

  factory PageSummary.fromJson(Json json) =>
      PageSummary(slug: str(json['slug']), kind: str(json['kind']), title: str(json['title']));

  final String slug;
  final String kind;
  final String title;
}

class PageContent {
  const PageContent({required this.title, required this.body, required this.version});

  factory PageContent.fromJson(Json json) => PageContent(
    title: str(json['title']),
    body: str(json['body']),
    version: (json['current_version'] as num?)?.toInt() ?? 0,
  );

  final String title;
  final String body;
  final int version;
}
