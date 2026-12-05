import 'package:material_ui/material_ui.dart';

/// Thème Material 3 aux couleurs de l'opérateur ; clair et sombre.
ThemeData buildTheme(Color primary, Color secondary, Brightness brightness) {
  final scheme = ColorScheme.fromSeed(
    seedColor: primary,
    secondary: secondary,
    brightness: brightness,
  );
  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    visualDensity: VisualDensity.standard,
    inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder()),
    cardTheme: const CardThemeData(margin: EdgeInsets.symmetric(vertical: 6)),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: const Size(64, 48)),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(minimumSize: const Size(64, 48)),
    ),
  );
}
