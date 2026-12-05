import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

import 'app.dart';
import 'core/push.dart';
import 'data/repositories/auth_repository.dart';
import 'state/providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  final info = await PackageInfo.fromPlatform();
  var deviceId = prefs.getString('device_id');
  if (deviceId == null) {
    deviceId = const Uuid().v4();
    await prefs.setString('device_id', deviceId);
  }
  final push = await PushService.init();

  final container = ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(prefs),
      installedVersionProvider.overrideWithValue(info.version),
      deviceInfoProvider.overrideWithValue(
        DeviceInfo(
          deviceId: deviceId,
          platform: Platform.isIOS ? 'ios' : 'android',
          appVersion: info.version,
        ),
      ),
    ],
  );

  // Envoie le jeton push au backend à chaque connexion.
  container.listen(isLoggedInProvider, (previous, loggedIn) async {
    if (!loggedIn || previous == true) return;
    final token = await push.token();
    if (token == null) return;
    try {
      await container.read(profileRepositoryProvider).registerPushToken(token, push.platform);
    } catch (_) {}
  }, fireImmediately: true);

  runApp(UncontrolledProviderScope(container: container, child: const LotoPreneurApp()));
}
