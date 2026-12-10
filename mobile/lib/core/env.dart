/// Paramètres de compilation de l'application (un jeu par opérateur / flavor).
///
/// Fournis par `--dart-define` (voir README) ; aucune valeur secrète ici.
class Env {
  const Env._();

  /// Identifiant de l'opérateur (flavor Android).
  static const flavor = String.fromEnvironment('APP_FLAVOR', defaultValue: 'lotopreneur');

  /// Racine du backend Django, sans barre finale (ex. https://demo.lotopreneur.ht).
  static const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  /// Chemin de la page de retour PlopPlop interceptée par la WebView de paiement.
  static const paymentReturnPath = '/paiement/retour';

  static String get apiRoot => '$apiBaseUrl/api/v1/';
}
