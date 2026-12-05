import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/ui/router.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fake_backend.dart';
import 'helpers/harness.dart';
import 'models_test.dart' show sampleApplication, sampleCall;

const story = {
  'id': 's1',
  'title': 'Le pain de Lakay',
  'body': '## Début\nUne **boulangerie** à Pétion-Ville.',
  'body_html': '',
  'photo': null,
  'department': 'OUE',
  'published_at': '2026-12-01T10:00:00-05:00',
};

FakeBackend richBackend() => defaultBackend()
  ..on('GET', 'tickets/', FakeResponse.fixture('tickets_after'))
  ..on('GET', 'prizes/', FakeResponse.fixture('prizes'))
  ..on('GET', 'wallet/transactions/', FakeResponse.fixture('transactions'))
  ..on('GET', 'withdrawals/', FakeResponse.fixture('withdrawals'))
  ..on('GET', 'impact/', FakeResponse.fixture('impact'))
  ..on('GET', 'fund/stories/', const FakeResponse(200, [story]))
  ..on('GET', 'fund/calls/', const FakeResponse(200, [sampleCall]))
  ..on('GET', 'fund/calls/c1/', const FakeResponse(200, sampleCall))
  ..on('GET', 'fund/applications/', const FakeResponse(200, [sampleApplication]))
  ..on(
    'GET',
    'pages/',
    const FakeResponse(200, [
      {
        'slug': 'cgu',
        'kind': 'terms',
        'title': 'Conditions générales',
        'current_version': 1,
        'updated_at': '2026-12-01T10:00:00-05:00',
      },
    ]),
  )
  ..on(
    'GET',
    'pages/cgu/',
    const FakeResponse(200, {
      'slug': 'cgu',
      'kind': 'terms',
      'title': 'Conditions générales',
      'current_version': 2,
      'updated_at': '2026-12-01T10:00:00-05:00',
      'body': '# CGU\nArticle **1**.',
      'body_html': '',
    }),
  );

Future<void> go(WidgetTester tester, Harness h, String location, {bool push = true}) async {
  final router = h.container.read(routerProvider);
  push ? router.push(location) : router.go(location);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('billets et gains', (tester) async {
    final h = await pumpApp(tester, backend: richBackend(), loggedIn: true);
    await go(tester, h, '/tickets', push: false);
    expect(find.text('Gagnant'), findsOneWidget);
    expect(find.text('LP-2026W49-OUE-W4QKCV'), findsOneWidget);
    await tester.tap(find.text('Mes gains'));
    await tester.pumpAndSettle();
    expect(find.text('Tirage du dimanche — 250 HTG'), findsOneWidget);
    await tester.fling(find.byType(ListView).last, const Offset(0, 400), 1000);
    await tester.pumpAndSettle();
  });

  testWidgets('wallet et historique', (tester) async {
    final h = await pumpApp(tester, backend: richBackend(), loggedIn: true);
    await go(tester, h, '/wallet', push: false);
    expect(find.text('Solde total'), findsOneWidget);
    expect(find.text('Retirable'), findsOneWidget);
    await tester.tap(find.text('Historique'));
    await tester.pumpAndSettle();
    expect(find.text('Gain'), findsOneWidget);
    expect(find.text('+250 HTG'), findsOneWidget);
    expect(find.text('-425 HTG'), findsOneWidget);
    await tester.tap(find.text('Mes retraits'));
    await tester.pumpAndSettle();
    expect(find.text("En file d'attente"), findsOneWidget);
  });

  testWidgets('Fonds : appels, candidatures, histoires, impact', (tester) async {
    final h = await pumpApp(tester, backend: richBackend(), loggedIn: true);
    await go(tester, h, '/fund', push: false);
    expect(find.text('Appel 2027 — Ouest'), findsOneWidget);
    await tester.tap(find.text('Mes candidatures'));
    await tester.pumpAndSettle();
    expect(find.text('Boulangerie Lakay'), findsOneWidget);
    await tester.tap(find.text('Histoires'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Le pain de Lakay'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Une boulangerie à Pétion-Ville.'), findsOneWidget);
    await go(tester, h, '/impact');
    expect(find.text('billets vendus'), findsOneWidget);
  });

  testWidgets('nouvelle candidature : brouillon enregistré', (tester) async {
    final draft = Map<String, dynamic>.from(sampleApplication)
      ..['status'] = 'draft'
      ..['status_label'] = 'Brouillon'
      ..['eligibility_report'] = <Object>[]
      ..['disbursements'] = <Object>[];
    final backend = richBackend()
      ..on('POST', 'fund/applications/', FakeResponse(201, draft))
      ..on('GET', 'fund/applications/a1/', FakeResponse(200, draft));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    await go(tester, h, '/fund/apply/c1');
    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(0), 'Boulangerie Lakay');
    await tester.enterText(fields.at(1), 'x' * 220);
    await tester.enterText(fields.at(2), '180000');
    await tester.enterText(fields.at(3), '100 000');
    await tester.tap(find.text('Secteur'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Commerce').last);
    await tester.pumpAndSettle();
    final save = find.text('Enregistrer le brouillon');
    // Le Scrollable du formulaire (et non celui d'un champ multiligne).
    final form = find.descendant(of: find.byType(ListView), matching: find.byType(Scrollable));
    await tester.scrollUntilVisible(save, 300, scrollable: form.first);
    await tester.tap(save);
    await tester.pumpAndSettle();
    final body = h.backend.calls('POST', 'fund/applications/').single.data as Map;
    expect(body['call'], 'c1');
    expect(body['amount_requested'], '100000.00');
    expect(body['sector'], 'trade');
    expect(find.text('Soumettre la candidature'), findsOneWidget);
  });

  testWidgets('profil, pages, langue et déconnexion', (tester) async {
    final backend = richBackend()
      ..on('PATCH', 'me/', FakeResponse.fixture('me'))
      ..on('POST', 'auth/logout/', const FakeResponse(205, null));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    await go(tester, h, '/profile', push: false);
    expect(find.text('Wilda Jeanty'), findsOneWidget);
    expect(find.text('Ouest'), findsOneWidget);
    await tester.tap(find.text('Conditions générales'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Article 1.'), findsOneWidget);
    h.container.read(routerProvider).pop();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Français'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Kreyòl').last);
    await tester.pumpAndSettle();
    expect(h.backend.calls('PATCH', 'me/').single.data, {'preferred_language': 'ht'});
    expect(find.text('Pwofil'), findsWidgets);
    await tester.tap(find.text('Dekonekte'));
    await tester.pumpAndSettle();
    expect(h.tokens.tokens, isNull);
    expect(h.backend.calls('POST', 'auth/logout/'), hasLength(1));
  });

  testWidgets('code SMS et mot de passe oublié', (tester) async {
    final backend = richBackend()
      ..on('POST', 'auth/otp/send/', const FakeResponse(200, {'detail': 'sent'}))
      ..on('POST', 'auth/password/reset/', const FakeResponse(200, {'detail': 'sent'}))
      ..on(
        'POST',
        'auth/password/reset/confirm/',
        const FakeResponse(200, {'detail': 'password_changed'}),
      );
    final h = await pumpApp(tester, backend: backend);
    await go(tester, h, '/otp?phone=50937123456');
    expect(find.textContaining('+50937123456'), findsOneWidget);
    await tester.tap(find.text('Renvoyer le code'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(find.textContaining('Renvoyer dans'), findsOneWidget);
    await tester.pump(const Duration(seconds: 61));

    await go(tester, h, '/forgot-password');
    await tester.enterText(find.byType(TextFormField).first, '37123456');
    await tester.tap(find.text('Recevoir un code'));
    await tester.pumpAndSettle();
    final fields = find.byType(TextFormField);
    await tester.enterText(fields.at(1), '123456');
    await tester.enterText(fields.at(2), 'Nouveau-2026');
    await tester.tap(find.text('Changer le mot de passe'));
    await tester.pumpAndSettle();
    expect(h.backend.calls('POST', 'auth/password/reset/confirm/').single.data, {
      'phone_number': '50937123456',
      'code': '123456',
      'new_password': 'Nouveau-2026',
    });
  });
}
