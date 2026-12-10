import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/app.dart';
import 'package:lotopreneur/core/api/api_client.dart';
import 'package:lotopreneur/core/api/token_storage.dart';
import 'package:lotopreneur/state/providers.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_backend.dart';

/// Fixture modifiée : tirage en vente (clôture dans une heure).
Map<String, dynamic> openDraw() {
  final draw = Map<String, dynamic>.from(fixtureBody('draw_detail') as Map);
  final now = DateTime.now();
  draw
    ..['status'] = 'open'
    ..['sales_open_at'] = now.subtract(const Duration(hours: 1)).toIso8601String()
    ..['sales_close_at'] = now.add(const Duration(hours: 1)).toIso8601String()
    ..['draw_at'] = now.add(const Duration(hours: 2)).toIso8601String();
  return draw;
}

/// Backend par défaut : configuration, référentiels, tirages, profil et wallet.
FakeBackend defaultBackend() {
  final backend = FakeBackend()
    ..on('GET', 'config/', FakeResponse.fixture('config'))
    ..on('GET', 'departments/', FakeResponse.fixture('departments'))
    ..on('GET', 'pages/', const FakeResponse(200, []))
    ..on('GET', 'draws/', FakeResponse.fixture('draws'))
    ..on('GET', 'me/', FakeResponse.fixture('me'))
    ..on('GET', 'wallet/', FakeResponse.fixture('wallet_after'))
    ..on('GET', 'fund/calls/', const FakeResponse(200, []))
    ..on('GET', 'fund/applications/', const FakeResponse(200, []))
    ..on('GET', 'fund/stories/', const FakeResponse(200, []))
    ..on(
      'GET',
      'notifications/',
      const FakeResponse(200, {'next': null, 'previous': null, 'unread': 0, 'results': []}),
    );
  final draw = openDraw();
  backend.on('GET', 'draws/${draw['id']}/', FakeResponse(200, draw));
  return backend;
}

class Harness {
  Harness(this.backend, this.container, this.tokens);

  final FakeBackend backend;
  final ProviderContainer container;
  final MemoryTokenStorage tokens;
}

Future<Harness> pumpApp(
  WidgetTester tester, {
  FakeBackend? backend,
  bool loggedIn = false,
  String language = 'fr',
  String installedVersion = '1.0.0',
}) async {
  SharedPreferences.setMockInitialValues({'language': language});
  final prefs = await SharedPreferences.getInstance();
  final server = backend ?? defaultBackend();
  final tokens = MemoryTokenStorage();
  if (loggedIn) tokens.tokens = const Tokens(access: 'A', refresh: 'R');
  final container = ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(prefs),
      tokenStorageProvider.overrideWithValue(tokens),
      installedVersionProvider.overrideWithValue(installedVersion),
      apiClientProvider.overrideWith(
        (ref) => ApiClient(
          tokens: tokens,
          language: () => ref.read(languageProvider),
          onSessionExpired: () => ref.read(sessionProvider.notifier).expired(),
          dio: Dio()..httpClientAdapter = server,
          refreshDio: Dio()..httpClientAdapter = server,
          baseUrl: 'https://demo.test/api/v1/',
        ),
      ),
    ],
  );
  addTearDown(container.dispose);
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    UncontrolledProviderScope(container: container, child: const LotoPreneurApp()),
  );
  await tester.pumpAndSettle();
  return Harness(server, container, tokens);
}

/// Démonte l'app (arrête les comptes à rebours) avant la fin du test.
Future<void> unmount(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pump(const Duration(seconds: 2));
}
