import '../../core/money.dart';

typedef Json = Map<String, dynamic>;

DateTime? parseDate(Object? value) =>
    value is String && value.isNotEmpty ? DateTime.parse(value).toLocal() : null;

DateTime requireDate(Object? value) => parseDate(value)!;

Money money(Object? value) => Money.parse(value?.toString());

Money? moneyOrNull(Object? value) => value == null ? null : Money.parse(value.toString());

String str(Object? value) => value?.toString() ?? '';

List<String> strList(Object? value) =>
    value is List ? value.map((e) => e.toString()).toList() : const [];

List<Json> jsonList(Object? value) => value is List ? value.cast<Json>() : const [];
