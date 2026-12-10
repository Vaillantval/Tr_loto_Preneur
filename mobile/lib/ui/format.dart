import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../core/money.dart';
import '../l10n/gen/app_localizations.dart';

extension L10nX on BuildContext {
  AppLocalizations get l10n => AppLocalizations.of(this);

  /// Locale utilisée pour les dates et nombres (intl ne connaît pas le kreyòl : français).
  String get numberLocale {
    final code = Localizations.localeOf(this).languageCode;
    return code == 'ht' ? 'fr' : code;
  }

  String money(Money value) => value.format(Localizations.localeOf(this).languageCode);

  String date(DateTime value) => DateFormat.yMMMd(numberLocale).format(value.toLocal());

  String dateTime(DateTime value) =>
      DateFormat.yMMMd(numberLocale).add_Hm().format(value.toLocal());

  void showMessage(String message, {bool error = false}) {
    ScaffoldMessenger.of(this)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text(message),
          backgroundColor: error ? Theme.of(this).colorScheme.error : null,
        ),
      );
  }
}

/// Libellé d'une méthode de paiement PlopPlop.
String methodLabel(String method) => switch (method) {
  'moncash' => 'MonCash',
  'natcash' => 'NatCash',
  'kashpaw' => 'Kashpaw',
  'carte' => 'Carte bancaire',
  'all' => 'PlopPlop',
  _ => method,
};
