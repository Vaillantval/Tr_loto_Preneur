import 'dart:io';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';

/// Notifications push (Firebase). Désactivées sans `google-services.json` pour le flavor :
/// l'app fonctionne alors normalement, sans push.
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

  /// Demande l'autorisation, enregistre l'appareil auprès de Firebase et renvoie
  /// l'identifiant d'envoi (null si indisponible).
  Future<String?> token() async {
    if (!enabled) return null;
    try {
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission();
      final registered = messaging.onRegistered.first.timeout(const Duration(seconds: 20));
      await messaging.register();
      return await registered;
    } catch (error) {
      debugPrint('Jeton push indisponible : $error');
      return null;
    }
  }

  String get platform => Platform.isIOS ? 'ios' : 'android';
}
