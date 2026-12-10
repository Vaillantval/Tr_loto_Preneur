import 'json.dart';

class AppNotification {
  const AppNotification({
    required this.id,
    required this.event,
    required this.title,
    required this.body,
    required this.data,
    required this.isRead,
    required this.createdAt,
  });

  factory AppNotification.fromJson(Json json) => AppNotification(
    id: (json['id'] as num).toInt(),
    event: str(json['event']),
    title: str(json['title']),
    body: str(json['body']),
    data: (json['data'] as Json?) ?? const {},
    isRead: json['is_read'] == true,
    createdAt: requireDate(json['created_at']),
  );

  final int id;
  final String event;
  final String title;
  final String body;
  final Json data;
  final bool isRead;
  final DateTime createdAt;

  /// Écran de l'app à ouvrir (fourni par le serveur, ex. `/tickets`).
  String? get route => data['route'] as String?;

  AppNotification markRead() => AppNotification(
    id: id,
    event: event,
    title: title,
    body: body,
    data: data,
    isRead: true,
    createdAt: createdAt,
  );
}

class NotificationPreferences {
  const NotificationPreferences({required this.push, required this.email, required this.sms});

  factory NotificationPreferences.fromJson(Json json) => NotificationPreferences(
    push: json['push'] != false,
    email: json['email'] != false,
    sms: json['sms'] != false,
  );

  final bool push;
  final bool email;
  final bool sms;
}
