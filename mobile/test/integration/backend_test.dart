/// Parcours de bout en bout contre un vrai backend Django en mode démo.
///
/// Ignoré par défaut. Lancement (voir mobile/README.md) :
///   LOTO_BACKEND_URL=http://127.0.0.1:8000 flutter test test/integration
/// Phase « results » (après le tirage côté serveur) :
///   LOTO_PHASE=results LOTO_PHONE=509… LOTO_PASSWORD=… flutter test test/integration
library;

import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/core/api/api_client.dart';
import 'package:lotopreneur/core/api/token_storage.dart';
import 'package:lotopreneur/core/money.dart';
import 'package:lotopreneur/data/repositories/auth_repository.dart';
import 'package:lotopreneur/data/repositories/content_repository.dart';
import 'package:lotopreneur/data/repositories/draw_repository.dart';
import 'package:lotopreneur/data/repositories/notification_repository.dart';
import 'package:lotopreneur/data/repositories/profile_repository.dart';
import 'package:lotopreneur/data/repositories/wallet_repository.dart';
import 'package:lotopreneur/ui/screens/payment/payment_webview_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

final env = Platform.environment;
final baseUrl = env['LOTO_BACKEND_URL'];

void main() {
  late ApiClient api;
  late MemoryTokenStorage tokens;
  const device = DeviceInfo(deviceId: 'it-device', platform: 'android', appVersion: '1.0.0');

  setUp(() {
    tokens = MemoryTokenStorage();
    api = ApiClient(tokens: tokens, language: () => 'ht', baseUrl: '$baseUrl/api/v1/');
  });

  /// Simule le clic « Payer » du joueur sur la page de paiement démo, comme dans la WebView.
  Future<String> payInDemoCheckout(String paymentUrl) async {
    final web = Dio(
      BaseOptions(followRedirects: false, validateStatus: (s) => s != null && s < 400),
    );
    final page = await web.get<String>(paymentUrl);
    final cookie = page.headers['set-cookie']!.firstWhere((c) => c.startsWith('csrftoken='));
    final token = RegExp(r'name="csrfmiddlewaretoken" value="([^"]+)"').firstMatch(page.data!)![1];
    final result = await web.post<String>(
      paymentUrl,
      data: 'csrfmiddlewaretoken=$token&action=pay',
      options: Options(
        contentType: Headers.formUrlEncodedContentType,
        headers: {'Cookie': cookie.split(';').first, 'Referer': paymentUrl},
      ),
    );
    return result.headers.value('location')!;
  }

  test('inscription → dépôt simulé → achat → retrait', () async {
    SharedPreferences.setMockInitialValues({});
    final content = ContentRepository(api, await SharedPreferences.getInstance());
    final auth = AuthRepository(api, tokens, () => device);
    final draws = DrawRepository(api);
    final wallet = WalletRepository(api);
    final profile = ProfileRepository(api);

    final config = await content.config();
    expect(config.demoMode, isTrue);
    final phone = '5093${DateTime.now().millisecondsSinceEpoch % 10000000}'.padRight(11, '0');
    final password = 'Integration-2026';
    final result = await auth.register(
      RegistrationData(
        phoneNumber: phone,
        password: password,
        firstName: 'Test',
        lastName: 'Intégration',
        dateOfBirth: '1990-01-01',
        department: 'OUE',
        language: 'ht',
        acceptTerms: true,
      ),
    );
    expect(result.user.phoneNumber, phone);
    await auth.logout();
    await auth.login(phone, password);
    expect((await profile.me()).department, 'OUE');
    await profile.registerPushToken('fid-$phone', 'android');

    final deposit = await wallet.deposit(
      amount: Money.parse('200'),
      method: 'moncash',
      idempotencyKey: ApiClient.newIdempotencyKey(),
    );
    final returnUrl = await payInDemoCheckout(deposit.paymentUrl!);
    expect(isPaymentReturn(returnUrl), isTrue, reason: returnUrl);
    final confirmed = await wallet.getDeposit(deposit.id);
    expect(confirmed.isConfirmed, isTrue);
    expect((await wallet.balance()).available, Money.parse('200'));

    final open = (await draws.draws()).results.firstWhere((d) => d.isOnSale);
    final key = ApiClient.newIdempotencyKey();
    final order = await draws.order(drawId: open.id, quantity: 3, idempotencyKey: key);
    expect(order.isPaid, isTrue);
    final again = await draws.order(drawId: open.id, quantity: 3, idempotencyKey: key);
    expect(again.id, order.id, reason: 'même clé = même commande');
    expect((await draws.tickets()).results, hasLength(3));
    expect((await wallet.balance()).available, Money.parse('200') - open.ticketPrice * 3);

    final quote = await wallet.quote(Money.parse('100'), 'moncash');
    expect(quote.total, quote.amount + quote.fee);
    final withdrawal = await wallet.withdraw(
      amount: Money.parse('100'),
      method: 'moncash',
      recipient: phone,
      idempotencyKey: ApiClient.newIdempotencyKey(),
    );
    expect(withdrawal.isPending, isTrue);

    final inbox = await NotificationRepository(api).list();
    final events = inbox.items.map((n) => n.event).toList();
    expect(events, containsAll(['deposit.confirmed', 'order.paid']));
    expect(inbox.unread, inbox.items.length);
    final receipt = inbox.items.firstWhere((n) => n.event == 'order.paid');
    expect(receipt.title, startsWith('Tikè ou yo'), reason: 'joueur inscrit en kreyòl');
    stdout.writeln('LOTO_PHONE=$phone LOTO_PASSWORD=$password DRAW=${open.id}');
  }, skip: baseUrl == null || env['LOTO_PHASE'] == 'results' ? 'backend non configuré' : null);

  test('après le tirage : résultats, preuve, gains', () async {
    final auth = AuthRepository(api, tokens, () => device);
    final draws = DrawRepository(api);
    await auth.login(env['LOTO_PHONE']!, env['LOTO_PASSWORD']!);
    final tickets = (await draws.tickets()).results;
    final drawId = tickets.first.drawId;
    final results = await draws.results(drawId);
    expect(results.winners, isNotEmpty);
    final proof = await draws.proof(drawId);
    expect(proof.seedSecret, hasLength(64));
    expect(tickets.every((t) => t.status == 'winner' || t.status == 'loser'), isTrue);
    final prizes = (await draws.prizes()).results;
    expect(prizes.length, tickets.where((t) => t.isWinner).length);
  }, skip: baseUrl == null || env['LOTO_PHASE'] != 'results' ? 'phase results non demandée' : null);
}
