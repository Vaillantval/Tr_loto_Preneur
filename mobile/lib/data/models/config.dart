import 'package:flutter/painting.dart';

import '../../core/money.dart';
import 'json.dart';

class Language {
  const Language(this.code, this.name);

  final String code;
  final String name;
}

class AppVersionInfo {
  const AppVersionInfo({required this.minVersion, required this.latestVersion, this.apkUrl});

  factory AppVersionInfo.fromJson(Json json) => AppVersionInfo(
    minVersion: str(json['min_version']),
    latestVersion: str(json['latest_version']),
    apkUrl: json['apk_url'] as String?,
  );

  final String minVersion;
  final String latestVersion;
  final String? apkUrl;
}

/// Configuration publique de l'opérateur (`GET config/`), mise en cache pour le hors-ligne.
class SiteConfig {
  const SiteConfig({
    required this.raw,
    required this.name,
    required this.tagline,
    required this.logo,
    required this.primaryColor,
    required this.secondaryColor,
    required this.languages,
    required this.defaultLanguage,
    required this.demoMode,
    required this.otpRequired,
    required this.paymentMethods,
    required this.withdrawalMin,
    required this.withdrawalMax,
    required this.app,
    required this.contact,
  });

  factory SiteConfig.fromJson(Json json) {
    final site = (json['site'] as Json?) ?? const {};
    final withdrawal = (json['withdrawal'] as Json?) ?? const {};
    return SiteConfig(
      raw: json,
      name: str(site['name']).isEmpty ? 'LotoPreneur' : str(site['name']),
      tagline: str(site['tagline']),
      logo: site['logo'] as String?,
      primaryColor: parseColor(site['primary_color'], const Color(0xFF0B6E4F)),
      secondaryColor: parseColor(site['secondary_color'], const Color(0xFFF2A541)),
      languages: jsonList(
        json['languages'],
      ).map((l) => Language(str(l['code']), str(l['name']))).toList(),
      defaultLanguage: str(json['default_language']).isEmpty ? 'fr' : str(json['default_language']),
      demoMode: json['demo_mode'] == true,
      otpRequired: json['otp_required'] == true,
      paymentMethods: strList(json['payment_methods']),
      withdrawalMin: money(withdrawal['min'] ?? '0'),
      withdrawalMax: money(withdrawal['max'] ?? '0'),
      app: AppVersionInfo.fromJson((json['app'] as Json?) ?? const {}),
      contact: ((site['contact'] as Json?) ?? const {}).map(
        (key, value) => MapEntry(key, str(value)),
      ),
    );
  }

  final Json raw;
  final String name;
  final String tagline;
  final String? logo;
  final Color primaryColor;
  final Color secondaryColor;
  final List<Language> languages;
  final String defaultLanguage;
  final bool demoMode;
  final bool otpRequired;
  final List<String> paymentMethods;
  final Money withdrawalMin;
  final Money withdrawalMax;
  final AppVersionInfo app;
  final Map<String, String> contact;
}

Color parseColor(Object? value, Color fallback) {
  final text = str(value).replaceFirst('#', '');
  if (!RegExp(r'^[0-9a-fA-F]{6}$').hasMatch(text)) return fallback;
  return Color(int.parse('FF$text', radix: 16));
}

class Department {
  const Department(this.code, this.name);

  factory Department.fromJson(Json json) => Department(str(json['code']), str(json['name']));

  final String code;
  final String name;
}
