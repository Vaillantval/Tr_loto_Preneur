import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/state/providers.dart';
import 'package:lotopreneur/ui/router.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/fake_backend.dart';
import 'helpers/harness.dart';

Map<String, dynamic> page({required bool read}) => {
  'next': null,
  'previous': null,
  'unread': read ? 0 : 1,
  'results': [
    {
      'id': 7,
      'event': 'prize.won',
      'title': 'Félicitations, vous avez gagné !',
      'body': 'Votre billet LP-1 gagne 250 HTG.',
      'data': {'event': 'prize.won', 'route': '/wallet'},
      'is_read': read,
      'read_at': null,
      'created_at': '2026-12-04T21:00:00-05:00',
    },
  ],
};

void main() {
  testWidgets('cloche, liste, lecture puis ouverture de l’écran lié', (tester) async {
    var read = false;
    final backend = defaultBackend()
      ..handle('GET', 'notifications/', (_) => FakeResponse(200, page(read: read)))
      ..handle('POST', 'notifications/7/read/', (_) {
        read = true;
        return const FakeResponse(204, null);
      });
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    expect(find.text('1'), findsOneWidget); // pastille
    await tester.tap(find.byTooltip('Notifications'));
    await tester.pumpAndSettle();
    expect(find.text('Félicitations, vous avez gagné !'), findsOneWidget);
    await tester.tap(find.text('Félicitations, vous avez gagné !'));
    await tester.pumpAndSettle();
    expect(h.backend.calls('POST', 'notifications/7/read/'), hasLength(1));
    expect(find.text('Solde total'), findsOneWidget); // route /wallet ouverte
  });

  testWidgets('tout marquer comme lu et liste vide', (tester) async {
    var read = false;
    final backend = defaultBackend()
      ..handle('GET', 'notifications/', (_) => FakeResponse(200, page(read: read)))
      ..handle('POST', 'notifications/read-all/', (_) {
        read = true;
        return const FakeResponse(204, null);
      });
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).push('/notifications');
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Tout marquer comme lu'));
    await tester.pumpAndSettle();
    expect(h.backend.calls('POST', 'notifications/read-all/'), hasLength(1));
    expect(find.byIcon(Icons.notifications_none), findsOneWidget);
  });

  testWidgets('préférences de notification depuis le profil', (tester) async {
    final backend = defaultBackend()
      ..on('GET', 'notifications/', FakeResponse(200, page(read: true)))
      ..on(
        'GET',
        'me/notification-preferences/',
        const FakeResponse(200, {'push': true, 'email': true, 'sms': true}),
      )
      ..on(
        'PATCH',
        'me/notification-preferences/',
        const FakeResponse(200, {'push': true, 'email': true, 'sms': false}),
      );
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    h.container.read(routerProvider).go('/profile');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Notifications'));
    await tester.pumpAndSettle();
    expect(find.textContaining('toujours signalés'), findsOneWidget);
    await tester.tap(find.widgetWithText(SwitchListTile, 'SMS'));
    await tester.pumpAndSettle();
    expect(h.backend.calls('PATCH', 'me/notification-preferences/').single.data, {'sms': false});
  });

  testWidgets('déconnexion : l’appareil est retiré avant la fin de session', (tester) async {
    final backend = defaultBackend()
      ..on('GET', 'notifications/', FakeResponse(200, page(read: true)))
      ..on('DELETE', 'me/push-token/', const FakeResponse(204, null))
      ..on('POST', 'auth/logout/', const FakeResponse(205, null));
    final h = await pumpApp(tester, backend: backend, loggedIn: true);
    await h.container.read(sharedPreferencesProvider).setString(pushTokenKey, 'fid-42');
    h.container.read(routerProvider).go('/profile');
    await tester.pumpAndSettle();
    final logout = find.text('Se déconnecter');
    await tester.scrollUntilVisible(logout, 200, scrollable: find.byType(Scrollable).first);
    await tester.tap(logout);
    await tester.pumpAndSettle();
    final delete = h.backend.calls('DELETE', 'me/push-token/').single;
    expect(delete.data, {'token': 'fid-42'});
    expect(delete.headers['Authorization'], 'Bearer A');
    expect(h.tokens.tokens, isNull);
  });
}
