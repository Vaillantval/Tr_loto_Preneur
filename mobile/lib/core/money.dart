import 'package:intl/intl.dart';

/// Montant en HTG stocké en centimes entiers : jamais de `double` pour l'argent.
class Money implements Comparable<Money> {
  const Money(this.cents);

  final int cents;

  static const zero = Money(0);

  /// Lit un montant décimal renvoyé par l'API (« 250.00 », « -75.5 », « 100 »).
  factory Money.parse(String? value) {
    if (value == null || value.trim().isEmpty) return zero;
    final text = value.trim();
    final negative = text.startsWith('-');
    final unsigned = negative || text.startsWith('+') ? text.substring(1) : text;
    final parts = unsigned.split('.');
    if (parts.length > 2 || !RegExp(r'^\d*$').hasMatch(parts[0])) {
      throw FormatException('Montant invalide', value);
    }
    final whole = parts[0].isEmpty ? 0 : int.parse(parts[0]);
    var fraction = parts.length == 2 ? parts[1] : '';
    if (!RegExp(r'^\d*$').hasMatch(fraction)) throw FormatException('Montant invalide', value);
    fraction = '${fraction}00'.substring(0, 2);
    final cents = whole * 100 + int.parse(fraction);
    return Money(negative ? -cents : cents);
  }

  /// Saisie utilisateur : accepte la virgule comme séparateur décimal.
  static Money? tryParseInput(String input) {
    final cleaned = input.replaceAll(RegExp(r'[\s ]'), '').replaceAll(',', '.');
    if (cleaned.isEmpty || !RegExp(r'^\d+(\.\d{1,2})?$').hasMatch(cleaned)) return null;
    return Money.parse(cleaned);
  }

  /// Représentation envoyée à l'API (« 512.50 »).
  String toApi() {
    final sign = cents < 0 ? '-' : '';
    final abs = cents.abs();
    return '$sign${abs ~/ 100}.${(abs % 100).toString().padLeft(2, '0')}';
  }

  /// Affichage localisé (« 1 250 HTG », « 2,50 HTG ») sans passer par un flottant.
  String format(String locale) {
    final numberLocale = locale == 'ht' ? 'fr' : locale;
    final formatter = NumberFormat.decimalPattern(numberLocale);
    final abs = cents.abs();
    final whole = formatter.format(abs ~/ 100);
    final fraction = abs % 100;
    final text = fraction == 0
        ? whole
        : '$whole${formatter.symbols.DECIMAL_SEP}${fraction.toString().padLeft(2, '0')}';
    return '${cents < 0 ? '-' : ''}$text HTG';
  }

  Money operator +(Money other) => Money(cents + other.cents);
  Money operator -(Money other) => Money(cents - other.cents);
  Money operator *(int factor) => Money(cents * factor);
  bool operator <(Money other) => cents < other.cents;
  bool operator >(Money other) => cents > other.cents;
  bool operator <=(Money other) => cents <= other.cents;
  bool operator >=(Money other) => cents >= other.cents;
  bool get isNegative => cents < 0;
  bool get isZero => cents == 0;

  @override
  int compareTo(Money other) => cents.compareTo(other.cents);

  @override
  bool operator ==(Object other) => other is Money && other.cents == cents;

  @override
  int get hashCode => cents.hashCode;

  @override
  String toString() => toApi();
}
