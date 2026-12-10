import 'dart:async';
import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

import 'app.dart';
import 'core/push.dart';
import 'data/repositories/auth_repository.dart';
import 'state/data_providers.dart';
import 'state/providers.dart';
import 'ui/router.dart';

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

  // Push : identifiant envoyé au backend à chaque connexion (et à chaque renouvellement),
  // message affiché si l'app est ouverte, écran ouvert quand le joueur touche le push.
  Future<void> sendToken(String? token) async {
    if (token == null || !container.read(isLoggedInProvider)) return;
    try {
      await container.read(profileRepositoryProvider).registerPushToken(token, push.platform);
      await prefs.setString(pushTokenKey, token);
    } catch (_) {}
  }

  container.listen(isLoggedInProvider, (previous, loggedIn) async {
    if (loggedIn && previous != true) await sendToken(await push.token());
  }, fireImmediately: true);
  push.onTokenChanged.listen(sendToken);
  void open(String? route) => openRoute(container.read(routerProvider), route);

  push.onOpened.listen((message) => open(message.route));
  push.onForeground.listen((message) {
    container.invalidate(unreadCountProvider);
    scaffoldMessengerKey.currentState?.showSnackBar(
      SnackBar(
        content: Text(message.title.isEmpty ? message.body : '${message.title}\n${message.body}'),
        action: message.route == null
            ? null
            : SnackBarAction(label: 'OK', onPressed: () => open(message.route)),
      ),
    );
  });
  unawaited(push.initialMessage().then((message) => open(message?.route)));

  runApp(UncontrolledProviderScope(container: container, child: const LotoPreneurApp()));
}
