import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/api/api_client.dart';
import '../core/api/token_storage.dart';
import '../data/models/config.dart';
import '../data/models/user.dart';
import '../data/repositories/auth_repository.dart';
import '../data/repositories/content_repository.dart';
import '../data/repositories/draw_repository.dart';
import '../data/repositories/fund_repository.dart';
import '../data/repositories/notification_repository.dart';
import '../data/repositories/profile_repository.dart';
import '../data/repositories/wallet_repository.dart';

/// Remplacés au démarrage (main.dart) ou dans les tests.
final sharedPreferencesProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError('SharedPreferences'),
);
final tokenStorageProvider = Provider<TokenStorage>((ref) => SecureTokenStorage());
final deviceInfoProvider = Provider<DeviceInfo>(
  (ref) => const DeviceInfo(deviceId: 'unknown', platform: 'android', appVersion: '0.0.0'),
);

/// Langue de l'app (ht, fr, en), mémorisée sur l'appareil.
class LanguageNotifier extends Notifier<String> {
  static const key = 'language';
  static const supported = ['ht', 'fr', 'en'];

  @override
  String build() => ref.watch(sharedPreferencesProvider).getString(key) ?? 'fr';

  Future<void> set(String code) async {
    if (!supported.contains(code)) return;
    state = code;
    await ref.read(sharedPreferencesProvider).setString(key, code);
  }

  /// Première ouverture : langue par défaut de l'opérateur.
  Future<void> applyDefault(String code) async {
    if (ref.read(sharedPreferencesProvider).containsKey(key)) return;
    await set(code);
  }
}

final languageProvider = NotifierProvider<LanguageNotifier, String>(LanguageNotifier.new);

final apiClientProvider = Provider<ApiClient>((ref) {
  return ApiClient(
    tokens: ref.watch(tokenStorageProvider),
    language: () => ref.read(languageProvider),
    onSessionExpired: () => ref.read(sessionProvider.notifier).expired(),
  );
});

final authRepositoryProvider = Provider(
  (ref) => AuthRepository(
    ref.watch(apiClientProvider),
    ref.watch(tokenStorageProvider),
    () => ref.read(deviceInfoProvider),
  ),
);
final contentRepositoryProvider = Provider(
  (ref) => ContentRepository(ref.watch(apiClientProvider), ref.watch(sharedPreferencesProvider)),
);
final drawRepositoryProvider = Provider((ref) => DrawRepository(ref.watch(apiClientProvider)));
final walletRepositoryProvider = Provider((ref) => WalletRepository(ref.watch(apiClientProvider)));
final profileRepositoryProvider = Provider(
  (ref) => ProfileRepository(ref.watch(apiClientProvider)),
);
final fundRepositoryProvider = Provider((ref) => FundRepository(ref.watch(apiClientProvider)));
final notificationRepositoryProvider = Provider(
  (ref) => NotificationRepository(ref.watch(apiClientProvider)),
);

/// Clé de préférence où l'app garde l'identifiant push enregistré sur le serveur.
const pushTokenKey = 'push_token';

/// Configuration de l'opérateur (thème, langues, méthodes de paiement, bandeau démo).
final configProvider = FutureProvider<SiteConfig>((ref) async {
  final config = await ref.watch(contentRepositoryProvider).config();
  await ref.read(languageProvider.notifier).applyDefault(config.defaultLanguage);
  return config;
});

final departmentsProvider = FutureProvider<List<Department>>(
  (ref) => ref.watch(contentRepositoryProvider).departments(),
);

/// Joueur connecté (null = visiteur).
class SessionNotifier extends AsyncNotifier<User?> {
  @override
  Future<User?> build() async {
    final auth = ref.read(authRepositoryProvider);
    if (!await auth.hasSession()) return null;
    try {
      return await ref.read(profileRepositoryProvider).me();
    } catch (_) {
      // Jeton invalide ou hors ligne au démarrage : on repart en visiteur
      // seulement si les jetons ont été effacés par l'échec du rafraîchissement.
      return await auth.hasSession() ? null : null;
    }
  }

  Future<AuthResult> login(String phone, String password) async {
    final result = await ref.read(authRepositoryProvider).login(phone, password);
    state = AsyncData(result.user);
    await _syncLanguage(result.user);
    return result;
  }

  Future<AuthResult> register(RegistrationData data) async {
    final result = await ref.read(authRepositoryProvider).register(data);
    state = AsyncData(result.user);
    return result;
  }

  Future<void> verifyOtp(String phone, String code) async {
    final user = await ref.read(authRepositoryProvider).verifyOtp(phone, code);
    state = AsyncData(user ?? await ref.read(profileRepositoryProvider).me());
  }

  Future<void> refreshUser() async {
    if (state.value == null) return;
    state = AsyncData(await ref.read(profileRepositoryProvider).me());
  }

  void setUser(User user) => state = AsyncData(user);

  Future<void> logout() async {
    final pushToken = ref.read(sharedPreferencesProvider).getString(pushTokenKey);
    if (pushToken != null) {
      await ref.read(profileRepositoryProvider).unregisterPushToken(pushToken);
    }
    await ref.read(authRepositoryProvider).logout();
    state = const AsyncData(null);
  }

  /// Le rafraîchissement du jeton a échoué : retour à l'écran de connexion.
  void expired() => state = const AsyncData(null);

  Future<void> _syncLanguage(User user) async {
    if (LanguageNotifier.supported.contains(user.preferredLanguage)) {
      await ref.read(languageProvider.notifier).set(user.preferredLanguage);
    }
  }
}

final sessionProvider = AsyncNotifierProvider<SessionNotifier, User?>(SessionNotifier.new);

final isLoggedInProvider = Provider<bool>((ref) => ref.watch(sessionProvider).value != null);
