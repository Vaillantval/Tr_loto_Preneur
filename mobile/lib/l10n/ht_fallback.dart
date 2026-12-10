import 'package:cupertino_ui/cupertino_ui.dart'
    show CupertinoLocalizations, GlobalCupertinoLocalizations;
import 'package:flutter_localizations/flutter_localizations.dart' show GlobalWidgetsLocalizations;
import 'package:material_ui/material_ui.dart';

/// Flutter ne fournit pas le kreyòl pour ses propres widgets (calendrier, boutons
/// « Annuler »…) : on charge le français pour `ht`. Nos textes restent en kreyòl.
const _french = Locale('fr');

class HaitianMaterialLocalizations extends LocalizationsDelegate<MaterialLocalizations> {
  const HaitianMaterialLocalizations();

  static const delegate = HaitianMaterialLocalizations();

  @override
  bool isSupported(Locale locale) => locale.languageCode == 'ht';

  @override
  Future<MaterialLocalizations> load(Locale locale) =>
      GlobalMaterialLocalizations.delegate.load(_french);

  @override
  bool shouldReload(HaitianMaterialLocalizations old) => false;
}

class HaitianCupertinoLocalizations extends LocalizationsDelegate<CupertinoLocalizations> {
  const HaitianCupertinoLocalizations();

  static const delegate = HaitianCupertinoLocalizations();

  @override
  bool isSupported(Locale locale) => locale.languageCode == 'ht';

  @override
  Future<CupertinoLocalizations> load(Locale locale) =>
      GlobalCupertinoLocalizations.delegate.load(_french);

  @override
  bool shouldReload(HaitianCupertinoLocalizations old) => false;
}

class HaitianWidgetsLocalizations extends LocalizationsDelegate<WidgetsLocalizations> {
  const HaitianWidgetsLocalizations();

  static const delegate = HaitianWidgetsLocalizations();

  @override
  bool isSupported(Locale locale) => locale.languageCode == 'ht';

  @override
  Future<WidgetsLocalizations> load(Locale locale) =>
      GlobalWidgetsLocalizations.delegate.load(_french);

  @override
  bool shouldReload(HaitianWidgetsLocalizations old) => false;
}
