import 'package:dio/dio.dart';

import '../../core/api/api_client.dart';
import '../models/fund.dart';
import '../models/json.dart';

class FundRepository {
  FundRepository(this._api);

  final ApiClient _api;

  Future<List<FundCall>> calls() async {
    final data = await _api.get<List<dynamic>>('fund/calls/', auth: false);
    return data.cast<Json>().map(FundCall.fromJson).toList();
  }

  Future<FundCall> call(String id) async =>
      FundCall.fromJson(await _api.get<Json>('fund/calls/$id/', auth: false));

  Future<List<FundApplication>> applications() async {
    final data = await _api.get<List<dynamic>>('fund/applications/');
    return data.cast<Json>().map(FundApplication.fromJson).toList();
  }

  Future<FundApplication> application(String id) async =>
      FundApplication.fromJson(await _api.get<Json>('fund/applications/$id/'));

  Future<FundApplication> create(Json fields) async =>
      FundApplication.fromJson(await _api.post<Json>('fund/applications/', data: fields));

  Future<FundApplication> update(String id, Json fields) async =>
      FundApplication.fromJson(await _api.patch<Json>('fund/applications/$id/', data: fields));

  Future<void> uploadDocument(String id, String kind, MultipartFile file) => _api.upload(
    'fund/applications/$id/documents/',
    fields: {'kind': kind},
    files: {
      'file': [file],
    },
  );

  Future<FundApplication> submit(String id) async =>
      FundApplication.fromJson(await _api.post<Json>('fund/applications/$id/submit/'));

  Future<void> report(
    String id, {
    required String text,
    int? jobsCreated,
    String? revenue,
    List<MultipartFile> photos = const [],
  }) => _api.upload(
    'fund/applications/$id/reports/',
    fields: {'text': text, 'jobs_created': ?jobsCreated, 'revenue': ?revenue},
    files: {if (photos.isNotEmpty) 'photos': photos},
  );

  Future<List<Story>> stories() async {
    final data = await _api.get<List<dynamic>>('fund/stories/', auth: false);
    return data.cast<Json>().map(Story.fromJson).toList();
  }
}
