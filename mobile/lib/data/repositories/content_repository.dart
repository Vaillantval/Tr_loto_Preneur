import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_exception.dart';
import '../models/config.dart';
import '../models/fund.dart';
import '../models/json.dart';
import '../models/user.dart';

/// Configuration, référentiels et pages ; la configuration est mise en cache hors ligne.
class ContentRepository {
  ContentRepository(this._api, this._prefs);

  final ApiClient _api;
  final SharedPreferences _prefs;
  static const _configKey = 'cached_config';

  SiteConfig? cachedConfig() {
    final raw = _prefs.getString(_configKey);
    if (raw == null) return null;
    try {
      return SiteConfig.fromJson(jsonDecode(raw) as Json);
    } catch (_) {
      return null;
    }
  }

  Future<SiteConfig> config() async {
    try {
      final data = await _api.get<Json>('config/', auth: false);
      await _prefs.setString(_configKey, jsonEncode(data));
      return SiteConfig.fromJson(data);
    } on ApiException catch (error) {
      final cached = cachedConfig();
      if (error.isNetwork && cached != null) return cached;
      rethrow;
    }
  }

  Future<AppVersionInfo> appVersion() async =>
      AppVersionInfo.fromJson(await _api.get<Json>('app-version/', auth: false));

  Future<List<Department>> departments() async {
    final data = await _api.get<List<dynamic>>('departments/', auth: false);
    return data.cast<Json>().map(Department.fromJson).toList();
  }

  Future<List<PageSummary>> pages() async {
    final data = await _api.get<List<dynamic>>('pages/', auth: false);
    return data.cast<Json>().map(PageSummary.fromJson).toList();
  }

  Future<PageContent> page(String slug) async =>
      PageContent.fromJson(await _api.get<Json>('pages/$slug/', auth: false));

  Future<ImpactSummary> impact() async =>
      ImpactSummary(await _api.get<Json>('impact/', auth: false));
}
