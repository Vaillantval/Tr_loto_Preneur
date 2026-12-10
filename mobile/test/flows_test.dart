import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/core/api/api_client.dart';
import 'package:lotopreneur/core/api/token_storage.dart';
import 'package:lotopreneur/data/repositories/content_repository.dart';
import 'package:lotopreneur/ui/router.dart';
import 'package:lotopreneur/ui/screens/auth/phone_field.dart';
import 'package:lotopreneur/ui/screens/auth/register_screen.dart';
import 'package:lotopreneur/ui/screens/fund/labels.dart';
import 'package:lotopreneur/ui/screens/payment/payment_webview_screen.dart';
import 'package:lotopreneur/ui/screens/update_screen.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers/fake_backend.dart';
import 'helpers/harness.dart';
import 'models_test.dart' show sampleApplication, sampleCall;

void main() {
  group('utilitaires', () {
    test('numéros haïtiens', () {
      expect(normalizePhone('3712 3456'), '50937123456');
      expect(normalizePhone('+509 3712-3456'), '50937123456');
      expect(isValidPhone('3712345'), isFalse);
      expect(isValidPhone('50937123456'), isTrue);
    });

    test('âge révolu', () {
      expect(ageOn(DateTime(2008, 12, 5), DateTime(2026, 12, 4)), 17);
      expect(ageOn(DateTime(2008, 12, 4), DateTime(2026, 12, 4)), 18);
      expect(isoDate(DateTime(2001, 3, 9)), '2001-03-09');
    });

    test('versions', () {
      expect(compareVersions('1.0.0', '1.0.1'), lessThan(0));
      expect(compareVersions('1.10.0', '1.9.9'), greaterThan(0));
      expect(compareVersions('2.0.0+7', '2.0'), 0);
    });

    test('page de retour PlopPlop interceptée', () {
      expect(
        isPaymentReturn('https://demo.test/paiement/retour/?refference_id=DEP-1&statut=ok'),
        isTrue,
      );
      expect(isPaymentReturn('https://plopplop.solutionip.app/paiement/123'), isFalse);
    });

    test('Markdown simplifié', () {
      expect(
        plainMarkdown('## Titre\n**gras** et *ital*\n- point\n[lien](https://x)'),
        'Titre\ngras et ital\n• point\nlien',
      );
    });
  });

  test('configuration servie depuis le cache hors ligne', () async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final backend = FakeBackend()..on('GET', 'config/', FakeResponse.fixture('config'));
    ApiClient client(HttpClientAdapter adapter) => ApiClient(
      tokens: MemoryTokenStorage(),
      language: () => 'fr',
      dio: Dio()..httpClientAdapter = adapter,
      baseUrl: 'https://demo.test/api/v1/',
    );
    final online = ContentRepository(client(backend), prefs);
    expect((await online.config()).name, 'LotoPreneur');
    final offline = ContentRepository(client(OfflineAdapter()), prefs);
    expect((await offline.config()).demoMode, isTrue);
  });

  testWidgets('après paiement : attente puis confirmation et billets', (tester) async {
    var polls = 0;
    final pending = Map<String, dynamic>.from(fixtureBody('deposit_detail') as Map)
      ..['status'] = 'pending'
      ..['status_label'] = 'En attente de paiement';
    final backend = defaultBackend()
      ..handle('GET', 'deposits/dep1/', (_) {
        polls++;
        return polls < 3 ? FakeResponse(200, pending) : FakeResponse.fixture('deposit_detail');
      })
      ..on('GET', 'orders/o1/', FakeResponse.fixture('order_create'));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/deposits/dep1?order=o1');
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));
    expect(find.text('Vérification du paiement…'), findsOneWidget);
    for (var i = 0; i < 4; i++) {
      await tester.pump(const Duration(seconds: 3));
    }
    await tester.pump(const Duration(milliseconds: 100));
    expect(polls, 3);
    expect(find.text('Paiement de 500 HTG confirmé.'), findsOneWidget);
    expect(find.textContaining('LP-2026W49-OUE'), findsOneWidget);
    expect(find.text('Mes billets'), findsOneWidget);
  });

  testWidgets('inscription : contrôles locaux puis appel API', (tester) async {
    final backend = defaultBackend()
      ..on('POST', 'auth/register/', FakeResponse.fixture('register'));
    final h = await pumpApp(tester, backend: backend);
    h.container.read(routerProvider).push('/register');
    await tester.pumpAndSettle();
    final submit = find.widgetWithText(FilledButton, 'Créer un compte');
    await tester.scrollUntilVisible(submit, 300, scrollable: find.byType(Scrollable).last);
    await tester.tap(submit);
    await tester.pump();
    expect(find.text('Champ obligatoire.'), findsWidgets);
    expect(h.backend.calls('POST', 'auth/register/'), isEmpty);
  });

  testWidgets('candidature : conditions non remplies et versements', (tester) async {
    final backend = defaultBackend()
      ..on('GET', 'fund/applications/a1/', const FakeResponse(200, sampleApplication))
      ..on('GET', 'fund/calls/c1/', const FakeResponse(200, sampleCall));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/fund/applications/a1');
    await tester.pumpAndSettle();
    expect(find.text('Boulangerie Lakay'), findsOneWidget);
    expect(find.text('Trop élevé'), findsOneWidget);
    expect(find.text('Plan d\'affaires'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Versements'),
      300,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('Envoyer un rapport d\'étape'), findsOneWidget);
  });

  testWidgets('appel à projets : conditions, grille, bouton candidater', (tester) async {
    final backend = defaultBackend()
      ..on('GET', 'fund/calls/', const FakeResponse(200, [sampleCall]))
      ..on('GET', 'fund/calls/c1/', const FakeResponse(200, sampleCall));
    final h = await pumpApp(tester, backend: backend);
    h.container.read(routerProvider).go('/fund');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Appel 2027 — Ouest'));
    await tester.pumpAndSettle();
    expect(find.text('Âge minimum'), findsOneWidget);
    final apply = find.widgetWithText(FilledButton, 'Candidater');
    await tester.scrollUntilVisible(apply, 300, scrollable: find.byType(Scrollable).last);
    await tester.tap(apply);
    await tester.pumpAndSettle();
    expect(
      find.text('Connectez-vous pour accéder à cette partie.').evaluate().isEmpty &&
          find.widgetWithText(FilledButton, 'Se connecter').evaluate().isNotEmpty,
      isTrue,
    );
  });

  testWidgets('résultats et preuve d’un tirage publié', (tester) async {
    final draw = fixtureBody('draw_published') ?? fixtureBody('draw_detail');
    final id = (draw as Map)['id'];
    final backend = defaultBackend()
      ..on('GET', 'draws/$id/results/', FakeResponse.fixture('draw_results'))
      ..on('GET', 'draws/$id/proof/', FakeResponse.fixture('draw_proof'));
    final h = await pumpApp(tester, backend: backend);
    h.container.read(routerProvider).push('/draws/$id/results');
    await tester.pumpAndSettle();
    expect(find.text('Ouest'), findsOneWidget);
    expect(find.textContaining('250 HTG'), findsWidgets);
    await tester.tap(find.text('Preuve du tirage'));
    await tester.pumpAndSettle();
    expect(find.text('Graine secrète révélée'), findsOneWidget);
    await unmount(tester);
  });
}
