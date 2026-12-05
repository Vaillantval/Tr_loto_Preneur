import '../../core/api/api_client.dart';
import '../../core/money.dart';
import '../models/commerce.dart';
import '../models/json.dart';

class WalletRepository {
  WalletRepository(this._api);

  final ApiClient _api;

  Future<WalletBalance> balance() async => WalletBalance.fromJson(await _api.get<Json>('wallet/'));

  Future<Paginated<WalletTransaction>> transactions({String? next}) =>
      _api.page(next ?? 'wallet/transactions/', WalletTransaction.fromJson);

  Future<Deposit> deposit({
    required Money amount,
    required String method,
    required String idempotencyKey,
  }) async => Deposit.fromJson(
    await _api.post<Json>(
      'deposits/',
      idempotencyKey: idempotencyKey,
      data: {'amount': amount.toApi(), 'method': method},
    ),
  );

  Future<Deposit> getDeposit(String id) async =>
      Deposit.fromJson(await _api.get<Json>('deposits/$id/'));

  Future<WithdrawalQuote> quote(Money amount, String method) async => WithdrawalQuote.fromJson(
    await _api.post<Json>('withdrawals/quote/', data: {'amount': amount.toApi(), 'method': method}),
  );

  Future<Withdrawal> withdraw({
    required Money amount,
    required String method,
    required String recipient,
    required String idempotencyKey,
  }) async => Withdrawal.fromJson(
    await _api.post<Json>(
      'withdrawals/',
      idempotencyKey: idempotencyKey,
      data: {'amount': amount.toApi(), 'method': method, 'recipient': recipient},
    ),
  );

  Future<Paginated<Withdrawal>> withdrawals({String? next}) =>
      _api.page(next ?? 'withdrawals/', Withdrawal.fromJson);

  Future<Withdrawal> getWithdrawal(String id) async =>
      Withdrawal.fromJson(await _api.get<Json>('withdrawals/$id/'));
}
