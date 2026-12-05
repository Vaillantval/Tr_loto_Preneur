import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../models/json.dart';
import '../models/user.dart';

class ProfileRepository {
  ProfileRepository(this._api);

  final ApiClient _api;

  Future<User> me() async => User.fromJson(await _api.get<Json>('me/'));

  Future<User> update(Json changes) async =>
      User.fromJson(await _api.patch<Json>('me/', data: changes));

  Future<void> acceptTerms() => _api.post<Object?>('me/terms/accept/');

  Future<void> selfExclude(int days) =>
      _api.post<Object?>('me/self-exclusion/', data: {'days': days});

  Future<KycStatus> kyc() async => KycStatus.fromJson(await _api.get<Json>('me/kyc/'));

  /// Jeton Firebase pour les notifications push. L'endpoint arrive au lot 7 :
  /// un 404 est ignoré pour que l'app fonctionne déjà avec le backend actuel.
  Future<void> registerPushToken(String token, String platform) async {
    try {
      await _api.post<Object?>('me/push-token/', data: {'token': token, 'platform': platform});
    } on ApiException catch (error) {
      if (error.statusCode != 404 && error.statusCode != 405) rethrow;
    }
  }
}
