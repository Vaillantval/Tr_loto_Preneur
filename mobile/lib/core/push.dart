import 'dart:async';
import 'dart:io';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';

/// Message push réduit à ce dont l'app a besoin.
class PushMessage {
  const PushMessage({required this.title, required this.body, this.route});

  factory PushMessage.fromRemote(RemoteMessage message) => PushMessage(
    title: message.notification?.title ?? '',
    body: message.notification?.body ?? '',
    route: message.data['route'] as String?,
  );

  final String title;
  final String body;
  final String? route;
}

/// Notifications push (Firebase, envoi direct par identifiant d'installation — FID).
/// Désactivées sans `google-services.json` pour le flavor : l'app fonctionne sans push.
class PushService {
  PushService._(this.enabled);

  final bool enabled;

  static Future<PushService> init() async {
    try {
      await Firebase.initializeApp();
      return PushService._(true);
    } catch (error) {
      debugPrint('Push désactivé : $error');
      return PushService._(false);
    }
  }

  /// Demande l'autorisation, enregistre l'appareil et renvoie son FID (null si indisponible).
  Future<String?> token() async {
    if (!enabled) return null;
    try {
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission();
      final registered = messaging.onRegistered.first.timeout(const Duration(seconds: 20));
      await messaging.register();
      return await registered;
    } catch (error) {
      debugPrint('Identifiant push indisponible : $error');
      return null;
    }
  }

  /// Nouveaux identifiants (Firebase peut renouveler le FID).
  Stream<String> get onTokenChanged =>
      enabled ? FirebaseMessaging.instance.onRegistered : const Stream.empty();

  /// Push reçus app ouverte.
  Stream<PushMessage> get onForeground =>
      enabled ? FirebaseMessaging.onMessage.map(PushMessage.fromRemote) : const Stream.empty();

  /// Push touchés par le joueur (app en arrière-plan).
  Stream<PushMessage> get onOpened => enabled
      ? FirebaseMessaging.onMessageOpenedApp.map(PushMessage.fromRemote)
      : const Stream.empty();

  /// Push qui a lancé l'app.
  Future<PushMessage?> initialMessage() async {
    if (!enabled) return null;
    final message = await FirebaseMessaging.instance.getInitialMessage();
    return message == null ? null : PushMessage.fromRemote(message);
  }

  String get platform => Platform.isIOS ? 'ios' : 'android';
}
