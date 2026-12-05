import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/core/api/api_client.dart';
import 'package:lotopreneur/core/api/api_exception.dart';
import 'package:lotopreneur/core/api/token_storage.dart';

import 'helpers/fake_backend.dart';

void main() {
  late FakeBackend backend;
  late MemoryTokenStorage tokens;
  late ApiClient api;
  var expired = 0;
  var language = 'ht';

  setUp(() {
    backend = FakeBackend();
    tokens = MemoryTokenStorage();
    expired = 0;
    language = 'ht';
    final dio = Dio()..httpClientAdapter = backend;
    final refreshDio = Dio()..httpClientAdapter = backend;
    api = ApiClient(
      tokens: tokens,
      language: () => language,
      onSessionExpired: () => expired++,
      dio: dio,
      refreshDio: refreshDio,
      baseUrl: 'https://demo.test/api/v1/',
    );
  });

  test('envoie Accept-Language et le jeton', () async {
    tokens.tokens = const Tokens(access: 'A1', refresh: 'R1');
    backend.on('GET', 'wallet/', FakeResponse.fixture('wallet'));
    await api.get<Object?>('wallet/');
    final request = backend.requests.single;
    expect(request.headers['Accept-Language'], 'ht');
    expect(request.headers['Authorization'], 'Bearer A1');
  });

  test('pas de jeton sur les appels publics', () async {
    tokens.tokens = const Tokens(access: 'A1', refresh: 'R1');
    backend.on('GET', 'config/', FakeResponse.fixture('config'));
    await api.get<Object?>('config/', auth: false);
    expect(backend.requests.single.headers.containsKey('Authorization'), isFalse);
  });

  test('Idempotency-Key automatique sur orders, deposits et withdrawals', () async {
    backend.on('POST', 'deposits/', FakeResponse.fixture('deposit_create'));
    backend.on('POST', 'withdrawals/quote/', FakeResponse.fixture('wd_quote'));
    await api.post<Object?>('deposits/', data: {});
    await api.post<Object?>('withdrawals/quote/', data: {});
    expect(backend.requests[0].headers['Idempotency-Key'], isNotEmpty);
    expect(backend.requests[1].headers.containsKey('Idempotency-Key'), isFalse);
  });

  test('la clé fournie est conservée (nouvel essai = même clé)', () async {
    backend.on('POST', 'orders/', FakeResponse.fixture('order_create'));
    await api.post<Object?>('orders/', data: {}, idempotencyKey: 'cle-1');
    await api.post<Object?>('orders/', data: {}, idempotencyKey: 'cle-1');
    expect(backend.requests.map((r) => r.headers['Idempotency-Key']), ['cle-1', 'cle-1']);
  });

  test('401 → rafraîchit le jeton puis rejoue la requête', () async {
    tokens.tokens = const Tokens(access: 'old', refresh: 'R1');
    backend.handle('GET', 'me/', (request) {
      return request.headers['Authorization'] == 'Bearer new'
          ? FakeResponse.fixture('me')
          : const FakeResponse(401, {'code': 'token_not_valid', 'message': 'x', 'details': null});
    });
    backend.on(
      'POST',
      'auth/refresh/',
      const FakeResponse(200, {'access': 'new', 'refresh': 'R2'}),
    );
    final me = await api.get<Map<String, dynamic>>('me/');
    expect(me['phone_number'], '50937123456');
    expect(tokens.tokens!.access, 'new');
    expect(tokens.tokens!.refresh, 'R2');
    expect(backend.calls('POST', 'auth/refresh/').single.data, {'refresh': 'R1'});
    expect(expired, 0);
  });

  test('échec du rafraîchissement → session terminée et jetons effacés', () async {
    tokens.tokens = const Tokens(access: 'old', refresh: 'R1');
    backend.on('GET', 'me/', const FakeResponse(401, {'code': 'token_not_valid', 'message': 'x'}));
    backend.on('POST', 'auth/refresh/', const FakeResponse(401, {'code': 'token_not_valid'}));
    await expectLater(
      api.get<Object?>('me/'),
      throwsA(isA<ApiException>().having((e) => e.statusCode, 'status', 401)),
    );
    expect(tokens.tokens, isNull);
    expect(expired, 1);
  });

  test('401 sans jeton (mauvais identifiants) : pas de rafraîchissement', () async {
    backend.on('POST', 'auth/login/', FakeResponse.fixture('login_bad'));
    await expectLater(
      api.post<Object?>('auth/login/', data: {}, auth: false),
      throwsA(
        isA<ApiException>()
            .having((e) => e.code, 'code', 'invalid_credentials')
            .having((e) => e.message, 'message', 'Numéro ou mot de passe incorrect.'),
      ),
    );
    expect(backend.calls('POST', 'auth/refresh/'), isEmpty);
  });

  test('erreurs métier au format {code, message, details}', () async {
    backend.on('POST', 'orders/', FakeResponse.fixture('order_big'));
    try {
      await api.post<Object?>('orders/', data: {});
      fail('exception attendue');
    } on ApiException catch (error) {
      expect(error.code, 'ticket_limit');
      expect(error.statusCode, 400);
      expect(error.isNetwork, isFalse);
    }
  });

  test('détails de validation par champ', () {
    const error = ApiException(
      code: 'invalid',
      message: 'Données invalides.',
      details: {
        'password': ['Trop court.', 'Trop simple.'],
      },
    );
    expect(error.fieldErrors, {'password': 'Trop court. Trop simple.'});
  });

  test('coupure réseau → erreur réseau', () async {
    final offline = ApiClient(
      tokens: tokens,
      language: () => 'fr',
      dio: Dio()..httpClientAdapter = OfflineAdapter(),
      baseUrl: 'https://demo.test/api/v1/',
    );
    await expectLater(
      offline.get<Object?>('config/'),
      throwsA(isA<ApiException>().having((e) => e.isNetwork, 'network', isTrue)),
    );
  });

  test('pagination par curseur', () async {
    backend.on('GET', 'tickets/', FakeResponse.fixture('tickets_after'));
    final page = await api.page('tickets/', (json) => json['code'] as String);
    expect(page.results, hasLength(20));
    expect(page.hasMore, isFalse);
  });
}
