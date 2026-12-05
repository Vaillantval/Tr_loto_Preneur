import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:lotopreneur/ui/router.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fake_backend.dart';
import 'helpers/harness.dart';

void main() {
  testWidgets('accueil visiteur : bandeau démo, tirages, bouton connexion', (tester) async {
    await pumpApp(tester);
    expect(find.textContaining('DÉMO'), findsOneWidget);
    expect(find.text('Tirage du dimanche'), findsOneWidget);
    expect(find.text('Grand tirage physique'), findsOneWidget);
    expect(find.text('Se connecter'), findsWidgets);
    expect(find.text('Accueil'), findsOneWidget);
  });

  testWidgets('l’app suit la langue choisie (kreyòl)', (tester) async {
    await pumpApp(tester, language: 'ht');
    expect(find.text('Akèy'), findsOneWidget);
    expect(find.text('Tikè'), findsOneWidget);
    expect(find.textContaining('DEMO'), findsOneWidget);
  });

  testWidgets('Accept-Language suit la langue de l’app', (tester) async {
    final h = await pumpApp(tester, language: 'en');
    expect(h.backend.calls('GET', 'config/').last.headers['Accept-Language'], 'en');
    expect(find.text('Home'), findsOneWidget);
  });

  testWidgets('mise à jour forcée si la version installée est trop ancienne', (tester) async {
    await pumpApp(tester, installedVersion: '0.9.0');
    expect(find.text('Mise à jour nécessaire'), findsOneWidget);
    expect(find.text('Tirage du dimanche'), findsNothing);
  });

  testWidgets('connexion : numéro normalisé, wallet affiché', (tester) async {
    final backend = defaultBackend()..on('POST', 'auth/login/', FakeResponse.fixture('login'));
    final h = await pumpApp(tester, backend: backend);
    await tester.tap(find.widgetWithText(TextButton, 'Se connecter'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).at(0), '3712 3456');
    await tester.enterText(find.byType(TextFormField).at(1), 'Motdepasse-2026');
    await tester.tap(find.widgetWithText(FilledButton, 'Se connecter'));
    await tester.pumpAndSettle();
    final login = h.backend.calls('POST', 'auth/login/').single;
    expect(login.data['phone_number'], '50937123456');
    expect(login.data['device_id'], isNotNull);
    expect(h.tokens.tokens!.access, 'jwt-test-token');
    expect(find.text('LotoWallet'), findsOneWidget);
    expect(find.textContaining('250'), findsWidgets);
  });

  testWidgets('connexion refusée : message du serveur', (tester) async {
    final backend = defaultBackend()..on('POST', 'auth/login/', FakeResponse.fixture('login_bad'));
    await pumpApp(tester, backend: backend);
    await tester.tap(find.widgetWithText(TextButton, 'Se connecter'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).at(0), '37123456');
    await tester.enterText(find.byType(TextFormField).at(1), 'faux');
    await tester.tap(find.widgetWithText(FilledButton, 'Se connecter'));
    await tester.pumpAndSettle();
    expect(find.text('Numéro ou mot de passe incorrect.'), findsOneWidget);
  });

  testWidgets('onglets réservés : invitation à se connecter', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Billets'));
    await tester.pumpAndSettle();
    expect(find.text('Connectez-vous pour accéder à cette partie.'), findsOneWidget);
  });

  testWidgets('achat payé par le wallet : une seule clé d’idempotence', (tester) async {
    final draw = openDraw();
    final backend = defaultBackend()..on('POST', 'orders/', FakeResponse.fixture('order_create'));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/draws/${draw['id']}');
    await tester.pumpAndSettle();
    expect(find.text('Acheter des billets'), findsOneWidget);
    await tester.tap(find.byTooltip('Plus'));
    await tester.tap(find.byTooltip('Plus'));
    await tester.pump();
    final buy = find.widgetWithText(FilledButton, 'Acheter pour 75 HTG');
    await tester.scrollUntilVisible(buy, 200, scrollable: find.byType(Scrollable).last);
    await tester.pump(const Duration(milliseconds: 500));
    await tester.tap(buy);
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 300));
    }
    final order = h.backend.calls('POST', 'orders/').single;
    expect(order.data, {'draw': draw['id'], 'quantity': 3});
    expect(order.headers['Idempotency-Key'], isNotEmpty);
    expect(find.text('Bonne chance !'), findsOneWidget);
    expect(find.textContaining('LP-2026W49-OUE'), findsWidgets);
    await unmount(tester);
  });

  testWidgets('solde insuffisant : montant manquant et moyen de paiement', (tester) async {
    final draw = openDraw();
    const empty = {
      'currency': 'HTG',
      'total': '0.00',
      'available': '0.00',
      'winnings': '0.00',
      'locked': '0.00',
      'withdrawable': '0.00',
    };
    final backend = defaultBackend()..on('GET', 'wallet/', const FakeResponse(200, empty));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/draws/${draw['id']}');
    await tester.pumpAndSettle();
    final pay = find.widgetWithText(FilledButton, 'Payer et acheter');
    await tester.drag(find.byType(ListView).last, const Offset(0, -600));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.textContaining('Solde insuffisant'), findsOneWidget);
    expect(tester.widget<FilledButton>(pay).onPressed, isNull);
    await unmount(tester);
  });

  testWidgets('retrait : devis puis confirmation vers le numéro saisi', (tester) async {
    final backend = defaultBackend()
      ..on('POST', 'withdrawals/quote/', FakeResponse.fixture('wd_quote'))
      ..on('POST', 'withdrawals/', FakeResponse.fixture('wd_create'));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/wallet/withdraw');
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).first, '100');
    await tester.tap(find.text('Voir les frais'));
    await tester.pumpAndSettle();
    expect(find.text('102,50 HTG'), findsOneWidget);
    await tester.tap(find.text('Confirmer le retrait'));
    await tester.pumpAndSettle();
    final request = h.backend.calls('POST', 'withdrawals/').single;
    expect(request.data, {'amount': '100.00', 'method': 'moncash', 'recipient': '50937123456'});
    expect(find.textContaining('Position dans la file : 1'), findsOneWidget);
  });

  testWidgets('dépôt : montant minimum puis WebView de paiement', (tester) async {
    final h = await pumpApp(tester, loggedIn: true);
    h.container.read(routerProvider).push('/wallet/deposit');
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField).first, '10');
    await tester.tap(find.text('MonCash'));
    await tester.pump();
    await tester.tap(find.text('Continuer vers le paiement'));
    await tester.pump();
    expect(find.textContaining('Dépôt minimum'), findsOneWidget);
    expect(h.backend.calls('POST', 'deposits/'), isEmpty);
  });

  testWidgets('Fonds : appels publics, candidatures réservées', (tester) async {
    final h = await pumpApp(tester);
    h.container.read(routerProvider).go('/fund');
    await tester.pumpAndSettle();
    expect(find.text('Aucun appel à projets pour le moment.'), findsOneWidget);
    await tester.tap(find.text('Mes candidatures'));
    await tester.pumpAndSettle();
    expect(find.text('Connectez-vous pour accéder à cette partie.'), findsOneWidget);
    expect(GoRouter.of(tester.element(find.byType(Scaffold).first)), isNotNull);
  });
}
