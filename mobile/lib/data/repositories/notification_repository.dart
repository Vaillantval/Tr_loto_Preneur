import '../../core/api/api_client.dart';
import '../models/json.dart';
import '../models/notification.dart';

class NotificationPage {
  const NotificationPage({required this.items, required this.unread, this.next});

  final List<AppNotification> items;
  final int unread;
  final String? next;
}

class NotificationRepository {
  NotificationRepository(this._api);

  final ApiClient _api;

  Future<NotificationPage> list({String? next}) async {
    final data = await _api.get<Json>(next ?? 'notifications/');
    return NotificationPage(
      items: jsonList(data['results']).map(AppNotification.fromJson).toList(),
      unread: (data['unread'] as num?)?.toInt() ?? 0,
      next: data['next'] as String?,
    );
  }

  Future<void> markRead(int id) => _api.post<Object?>('notifications/$id/read/');

  Future<void> markAllRead() => _api.post<Object?>('notifications/read-all/');

  Future<NotificationPreferences> preferences() async =>
      NotificationPreferences.fromJson(await _api.get<Json>('me/notification-preferences/'));

  Future<NotificationPreferences> updatePreferences(Json changes) async =>
      NotificationPreferences.fromJson(
        await _api.patch<Json>('me/notification-preferences/', data: changes),
      );
}
