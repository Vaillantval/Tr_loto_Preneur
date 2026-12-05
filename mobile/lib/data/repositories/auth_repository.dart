import '../../core/api/api_client.dart';
import '../../core/api/token_storage.dart';
import '../models/json.dart';
import '../models/user.dart';

class DeviceInfo {
  const DeviceInfo({required this.deviceId, required this.platform, required this.appVersion});

  final String deviceId;
  final String platform;
  final String appVersion;

  Json toJson() => {'device_id': deviceId, 'platform': platform, 'app_version': appVersion};
}

class RegistrationData {
  const RegistrationData({
    required this.phoneNumber,
    required this.password,
    required this.firstName,
    required this.lastName,
    required this.dateOfBirth,
    required this.department,
    required this.language,
    required this.acceptTerms,
    this.email = '',
  });

  final String phoneNumber;
  final String password;
  final String firstName;
  final String lastName;
  final String dateOfBirth;
  final String department;
  final String language;
  final bool acceptTerms;
  final String email;

  Json toJson() => {
    'phone_number': phoneNumber,
    'password': password,
    'first_name': firstName,
    'last_name': lastName,
    'date_of_birth': dateOfBirth,
    'department': department,
    'preferred_language': language,
    'accept_terms': acceptTerms,
    if (email.isNotEmpty) 'email': email,
  };
}

class AuthRepository {
  AuthRepository(this._api, this._tokens, this._device);

  final ApiClient _api;
  final TokenStorage _tokens;
  final DeviceInfo Function() _device;

  Future<AuthResult> login(String phone, String password) async {
    final data = await _api.post<Json>(
      'auth/login/',
      auth: false,
      data: {'phone_number': phone, 'password': password, ..._device().toJson()},
    );
    final result = AuthResult.fromJson(data);
    await _tokens.write(result.tokens);
    return result;
  }

  Future<AuthResult> register(RegistrationData registration) async {
    final data = await _api.post<Json>(
      'auth/register/',
      auth: false,
      data: {...registration.toJson(), ..._device().toJson()},
    );
    final result = AuthResult.fromJson(data);
    await _tokens.write(result.tokens);
    return result;
  }

  Future<void> sendOtp(String phone, {String purpose = 'register'}) => _api.post<Object?>(
    'auth/otp/send/',
    auth: false,
    data: {'phone_number': phone, 'purpose': purpose},
  );

  /// Vérifie le code d'inscription ; renvoie de nouveaux jetons si le backend en fournit.
  Future<User?> verifyOtp(String phone, String code) async {
    final data = await _api.post<Json>(
      'auth/otp/verify/',
      auth: false,
      data: {'phone_number': phone, 'code': code, ..._device().toJson()},
    );
    if (data['tokens'] is Json) {
      final result = AuthResult.fromJson(data);
      await _tokens.write(result.tokens);
      return result.user;
    }
    return data['user'] is Json ? User.fromJson(data['user'] as Json) : null;
  }

  Future<void> requestPasswordReset(String phone) =>
      _api.post<Object?>('auth/password/reset/', auth: false, data: {'phone_number': phone});

  Future<void> confirmPasswordReset(String phone, String code, String newPassword) =>
      _api.post<Object?>(
        'auth/password/reset/confirm/',
        auth: false,
        data: {'phone_number': phone, 'code': code, 'new_password': newPassword},
      );

  Future<void> logout() async {
    final stored = await _tokens.read();
    try {
      if (stored != null) {
        await _api.post<Object?>('auth/logout/', data: {'refresh': stored.refresh});
      }
    } catch (_) {
      // La déconnexion locale ne dépend pas du réseau.
    } finally {
      await _tokens.clear();
    }
  }

  Future<bool> hasSession() async => (await _tokens.read()) != null;
}
