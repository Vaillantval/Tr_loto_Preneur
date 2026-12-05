import 'dart:async';

import 'package:dio/dio.dart';
import 'package:uuid/uuid.dart';

import '../env.dart';
import 'api_exception.dart';
import 'token_storage.dart';

/// Chemins dont le POST crée de l'argent ou des billets : `Idempotency-Key` obligatoire.
const idempotentPaths = ['orders/', 'deposits/', 'withdrawals/'];

/// Réponse paginée par curseur (`{next, previous, results}`).
class Paginated<T> {
  const Paginated({required this.results, this.next});

  final List<T> results;
  final String? next;

  bool get hasMore => next != null;

  static Paginated<T> fromJson<T>(Object? data, T Function(Map<String, dynamic>) parse) {
    if (data is List) {
      return Paginated(results: data.cast<Map<String, dynamic>>().map(parse).toList());
    }
    final map = data! as Map<String, dynamic>;
    return Paginated(
      results: (map['results'] as List).cast<Map<String, dynamic>>().map(parse).toList(),
      next: map['next'] as String?,
    );
  }
}

/// Client HTTP de l'API `/api/v1/` : JWT avec rafraîchissement automatique,
/// `Accept-Language`, `Idempotency-Key` et erreurs `{code, message, details}`.
class ApiClient {
  ApiClient({
    required this.tokens,
    required this.language,
    this.onSessionExpired,
    Dio? dio,
    Dio? refreshDio,
    String? baseUrl,
  }) : dio = dio ?? Dio(),
       _refreshDio = refreshDio ?? Dio() {
    final root = baseUrl ?? Env.apiRoot;
    for (final client in [this.dio, _refreshDio]) {
      client.options
        ..baseUrl = root
        ..connectTimeout = const Duration(seconds: 15)
        ..receiveTimeout = const Duration(seconds: 30)
        ..headers['Accept'] = 'application/json';
    }
    this.dio.interceptors.add(QueuedInterceptorsWrapper(onRequest: _onRequest, onError: _onError));
  }

  final Dio dio;
  final Dio _refreshDio;
  final TokenStorage tokens;

  /// Langue courante de l'app (ht, fr, en), envoyée en `Accept-Language`.
  final String Function() language;

  /// Appelé quand le rafraîchissement échoue : la session est terminée.
  final void Function()? onSessionExpired;

  static const _uuid = Uuid();
  static const _retriedKey = 'auth_retried';
  static const _authKey = 'auth';

  static String newIdempotencyKey() => _uuid.v4();

  Future<void> _onRequest(RequestOptions options, RequestInterceptorHandler handler) async {
    options.headers['Accept-Language'] = language();
    if (options.extra[_authKey] != false) {
      final stored = await tokens.read();
      if (stored != null) options.headers['Authorization'] = 'Bearer ${stored.access}';
    }
    final path = options.path;
    if (options.method == 'POST' &&
        idempotentPaths.any((p) => path == p || path.endsWith('/$p')) &&
        !options.headers.containsKey('Idempotency-Key')) {
      options.headers['Idempotency-Key'] = newIdempotencyKey();
    }
    handler.next(options);
  }

  Future<void> _onError(DioException error, ErrorInterceptorHandler handler) async {
    final options = error.requestOptions;
    final hadToken = options.headers.containsKey('Authorization');
    if (error.response?.statusCode != 401 || !hadToken || options.extra[_retriedKey] == true) {
      return handler.next(error);
    }
    final refreshed = await _refresh();
    if (!refreshed) {
      onSessionExpired?.call();
      return handler.next(error);
    }
    final stored = await tokens.read();
    options
      ..headers['Authorization'] = 'Bearer ${stored!.access}'
      ..extra[_retriedKey] = true;
    try {
      handler.resolve(await dio.fetch<dynamic>(options));
    } on DioException catch (retryError) {
      handler.next(retryError);
    }
  }

  Future<bool> _refresh() async {
    final stored = await tokens.read();
    if (stored == null) return false;
    try {
      final response = await _refreshDio.post<Map<String, dynamic>>(
        'auth/refresh/',
        data: {'refresh': stored.refresh},
        options: Options(headers: {'Accept-Language': language()}),
      );
      final data = response.data!;
      await tokens.write(
        Tokens(
          access: data['access'] as String,
          refresh: (data['refresh'] as String?) ?? stored.refresh,
        ),
      );
      return true;
    } on DioException {
      await tokens.clear();
      return false;
    }
  }

  Future<T> _call<T>(Future<Response<dynamic>> Function() send) async {
    try {
      final response = await send();
      return response.data as T;
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  Options _options({bool auth = true, String? idempotencyKey}) =>
      Options(extra: {_authKey: auth}, headers: {'Idempotency-Key': ?idempotencyKey});

  Future<T> get<T>(String path, {Map<String, dynamic>? query, bool auth = true}) => _call(
    () => dio.get<dynamic>(
      path,
      queryParameters: query,
      options: _options(auth: auth),
    ),
  );

  Future<T> post<T>(String path, {Object? data, bool auth = true, String? idempotencyKey}) => _call(
    () => dio.post<dynamic>(
      path,
      data: data,
      options: _options(auth: auth, idempotencyKey: idempotencyKey),
    ),
  );

  Future<T> patch<T>(String path, {Object? data}) =>
      _call(() => dio.patch<dynamic>(path, data: data, options: _options()));

  /// Page suivante d'une liste paginée (URL absolue fournie par l'API).
  Future<Paginated<T>> page<T>(
    String pathOrUrl,
    T Function(Map<String, dynamic>) parse, {
    Map<String, dynamic>? query,
    bool auth = true,
  }) async {
    final data = await get<Object?>(pathOrUrl, query: query, auth: auth);
    return Paginated.fromJson(data, parse);
  }

  Future<Map<String, dynamic>> upload(
    String path, {
    required Map<String, Object> fields,
    required Map<String, List<MultipartFile>> files,
  }) {
    final form = FormData();
    fields.forEach((key, value) => form.fields.add(MapEntry(key, value.toString())));
    files.forEach((key, list) {
      for (final file in list) {
        form.files.add(MapEntry(key, file));
      }
    });
    return post<Map<String, dynamic>>(path, data: form);
  }
}
