import 'package:dio/dio.dart';

/// Erreur métier ou technique au format du backend `{code, message, details}`.
class ApiException implements Exception {
  const ApiException({required this.code, required this.message, this.details, this.statusCode});

  final String code;
  final String message;
  final Object? details;
  final int? statusCode;

  static const networkCode = 'network_error';
  static const unknownCode = 'unknown_error';

  bool get isNetwork => code == networkCode;
  bool get isUnauthorized => statusCode == 401;

  /// Erreurs de validation champ par champ (`details` = {champ: [messages]}).
  Map<String, String> get fieldErrors {
    final value = details;
    if (value is! Map) return const {};
    return {
      for (final entry in value.entries)
        entry.key.toString(): entry.value is List
            ? (entry.value as List).join(' ')
            : entry.value.toString(),
    };
  }

  factory ApiException.fromDio(DioException error) {
    final response = error.response;
    final data = response?.data;
    if (data is Map && data['code'] is String) {
      return ApiException(
        code: data['code'] as String,
        message: (data['message'] ?? data['code']).toString(),
        details: data['details'],
        statusCode: response?.statusCode,
      );
    }
    if (response == null) {
      return const ApiException(code: networkCode, message: '');
    }
    return ApiException(
      code: unknownCode,
      message: response.statusMessage ?? '',
      statusCode: response.statusCode,
    );
  }

  @override
  String toString() => 'ApiException($code, $statusCode): $message';
}
