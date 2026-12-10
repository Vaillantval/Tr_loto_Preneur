import '../../core/api/api_client.dart';
import '../models/commerce.dart';
import '../models/draw.dart';
import '../models/json.dart';

class DrawRepository {
  DrawRepository(this._api);

  final ApiClient _api;

  Future<Paginated<Draw>> draws({String? next}) =>
      _api.page(next ?? 'draws/', Draw.fromJson, auth: false);

  Future<Draw> draw(String id) async => Draw.fromJson(await _api.get<Json>('draws/$id/'));

  Future<DrawResults> results(String id) async =>
      DrawResults.fromJson(await _api.get<Json>('draws/$id/results/', auth: false));

  Future<DrawProof> proof(String id) async =>
      DrawProof(await _api.get<Json>('draws/$id/proof/', auth: false));

  /// Crée une commande ; `idempotencyKey` est généré une fois par action du joueur,
  /// pour qu'un nouvel essai après coupure réseau ne double pas l'achat.
  Future<Order> order({
    required String drawId,
    required int quantity,
    required String idempotencyKey,
    String? department,
    String? paymentMethod,
  }) async {
    final data = await _api.post<Json>(
      'orders/',
      idempotencyKey: idempotencyKey,
      data: {
        'draw': drawId,
        'quantity': quantity,
        'department': ?department,
        'payment_method': ?paymentMethod,
      },
    );
    return Order.fromJson(data);
  }

  Future<Order> getOrder(String id) async => Order.fromJson(await _api.get<Json>('orders/$id/'));

  Future<Paginated<Ticket>> tickets({String? next}) =>
      _api.page(next ?? 'tickets/', Ticket.fromJson);

  Future<Ticket> ticket(String code) async =>
      Ticket.fromJson(await _api.get<Json>('tickets/$code/'));

  Future<Paginated<Prize>> prizes({String? next}) => _api.page(next ?? 'prizes/', Prize.fromJson);
}
