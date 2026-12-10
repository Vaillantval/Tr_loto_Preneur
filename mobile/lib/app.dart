import 'package:cupertino_ui/cupertino_ui.dart' show GlobalCupertinoLocalizations;
import 'package:flutter_localizations/flutter_localizations.dart' show GlobalWidgetsLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'l10n/gen/app_localizations.dart';
import 'l10n/ht_fallback.dart';
import 'state/providers.dart';
import 'ui/router.dart';
import 'ui/screens/update_screen.dart';
import 'ui/theme.dart';
import 'ui/widgets/common.dart';

/// Messages globaux (push reçu app ouverte) hors de tout écran.
final scaffoldMessengerKey = GlobalKey<ScaffoldMessengerState>();

/// Version installée, fournie au démarrage (package_info_plus).
final installedVersionProvider = Provider<String>((ref) => '0.0.0');

class LotoPreneurApp extends ConsumerWidget {
  const LotoPreneurApp({super.key});

  static const supportedLocales = [Locale('ht'), Locale('fr'), Locale('en')];
  static const localizationsDelegates = <LocalizationsDelegate<dynamic>>[
    AppLocalizations.delegate,
    HaitianMaterialLocalizations.delegate,
    HaitianCupertinoLocalizations.delegate,
    HaitianWidgetsLocalizations.delegate,
    GlobalMaterialLocalizations.delegate,
    GlobalCupertinoLocalizations.delegate,
    GlobalWidgetsLocalizations.delegate,
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final config = ref.watch(configProvider);
    final language = ref.watch(languageProvider);
    final session = ref.watch(sessionProvider);
    final site = config.value ?? ref.read(contentRepositoryProvider).cachedConfig();
    final primary = site?.primaryColor ?? const Color(0xFF0B6E4F);
    final secondary = site?.secondaryColor ?? const Color(0xFFF2A541);
    final theme = buildTheme(primary, secondary, Brightness.light);
    final darkTheme = buildTheme(primary, secondary, Brightness.dark);
    final locale = Locale(language);

    Widget standalone(Widget home) => MaterialApp(
      title: site?.name ?? 'LotoPreneur',
      theme: theme,
      darkTheme: darkTheme,
      locale: locale,
      supportedLocales: supportedLocales,
      localizationsDelegates: localizationsDelegates,
      debugShowCheckedModeBanner: false,
      home: home,
    );

    if (site == null || session.isLoading && !session.hasValue) {
      if (config.hasError && site == null) {
        return standalone(
          Scaffold(
            body: Builder(
              builder: (context) =>
                  ErrorView(error: config.error!, onRetry: () => ref.invalidate(configProvider)),
            ),
          ),
        );
      }
      return standalone(const Scaffold(body: Center(child: CircularProgressIndicator())));
    }

    final installed = ref.watch(installedVersionProvider);
    if (compareVersions(installed, site.app.minVersion) < 0) {
      return standalone(
        ForceUpdateScreen(apkUrl: site.app.apkUrl, version: site.app.latestVersion),
      );
    }

    return MaterialApp.router(
      title: site.name,
      theme: theme,
      darkTheme: darkTheme,
      locale: locale,
      supportedLocales: supportedLocales,
      localizationsDelegates: localizationsDelegates,
      routerConfig: ref.watch(routerProvider),
      scaffoldMessengerKey: scaffoldMessengerKey,
      debugShowCheckedModeBanner: false,
    );
  }
}
