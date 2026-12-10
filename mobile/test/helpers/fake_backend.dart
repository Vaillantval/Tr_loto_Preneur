import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';

/// Réponses capturées sur le vrai backend (`test/fixtures/<nom>.json` : `{status, body}`).
Map<String, dynamic> fixture(String name) =>
    jsonDecode(File('test/fixtures/$name.json').readAsStringSync()) as Map<String, dynamic>;

dynamic fixtureBody(String name) => fixture(name)['body'];

class FakeResponse {
  const FakeResponse(this.status, this.body);

  factory FakeResponse.fixture(String name) {
    final data = fixture(name);
    return FakeResponse(data['status'] as int, data['body']);
  }

  final int status;
  final Object? body;
}

typedef Handler = FakeResponse Function(RequestOptions request);

/// Faux serveur pour dio : route « METHODE chemin » → réponse ; enregistre les requêtes.
class FakeBackend implements HttpClientAdapter {
  final routes = <String, Handler>{};
  final requests = <RequestOptions>[];

  void on(String method, String path, FakeResponse response) =>
      routes['$method $path'] = (_) => response;

  void handle(String method, String path, Handler handler) => routes['$method $path'] = handler;

  List<RequestOptions> calls(String method, String path) =>
      requests.where((r) => r.method == method && _path(r) == path).toList();

  static String _path(RequestOptions r) {
    final path = r.uri.path;
    final index = path.indexOf('/api/v1/');
    return index >= 0 ? path.substring(index + '/api/v1/'.length) : path;
  }

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    final handler = routes['${options.method} ${_path(options)}'];
    if (handler == null) {
      return ResponseBody.fromString(
        jsonEncode({'code': 'not_found', 'message': 'Not found', 'details': null}),
        404,
        headers: {
          Headers.contentTypeHeader: [Headers.jsonContentType],
        },
      );
    }
    final response = handler(options);
    return ResponseBody.fromString(
      jsonEncode(response.body),
      response.status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

/// Adaptateur qui simule une coupure réseau.
class OfflineAdapter implements HttpClientAdapter {
  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async => throw DioException.connectionError(requestOptions: options, reason: 'offline');

  @override
  void close({bool force = false}) {}
}
