import '../../core/money.dart';
import 'json.dart';

class OrderPayment {
  const OrderPayment({required this.depositId, required this.status, this.paymentUrl});

  factory OrderPayment.fromJson(Json json) => OrderPayment(
    depositId: str(json['deposit']),
    status: str(json['status']),
    paymentUrl: json['payment_url'] as String?,
  );

  final String depositId;
  final String status;
  final String? paymentUrl;
}

class Order {
  const Order({
    required this.id,
    required this.reference,
    required this.drawId,
    required this.pool,
    required this.quantity,
    required this.unitPrice,
    required this.amount,
    required this.status,
    required this.statusLabel,
    required this.failureReason,
    required this.tickets,
    this.payment,
  });

  factory Order.fromJson(Json json) => Order(
    id: str(json['id']),
    reference: str(json['reference']),
    drawId: str(json['draw']),
    pool: str(json['pool']),
    quantity: (json['quantity'] as num).toInt(),
    unitPrice: money(json['unit_price']),
    amount: money(json['amount']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    failureReason: str(json['failure_reason']),
    tickets: strList(json['tickets']),
    payment: json['payment'] is Json ? OrderPayment.fromJson(json['payment'] as Json) : null,
  );

  final String id;
  final String reference;
  final String drawId;
  final String pool;
  final int quantity;
  final Money unitPrice;
  final Money amount;
  final String status;
  final String statusLabel;
  final String failureReason;
  final List<String> tickets;
  final OrderPayment? payment;

  bool get isPaid => status == 'paid';
  bool get awaitsPayment => status == 'pending_payment';
}

class Ticket {
  const Ticket({
    required this.code,
    required this.drawId,
    required this.drawName,
    required this.drawAt,
    required this.pool,
    required this.price,
    required this.status,
    required this.statusLabel,
    this.orderNumber,
    this.prize,
  });

  factory Ticket.fromJson(Json json) => Ticket(
    code: str(json['code']),
    drawId: str(json['draw']),
    drawName: str(json['draw_name']),
    drawAt: requireDate(json['draw_at']),
    pool: str(json['pool']),
    price: money(json['price']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    orderNumber: (json['order_number'] as num?)?.toInt(),
    prize: moneyOrNull(json['prize']),
  );

  final String code;
  final String drawId;
  final String drawName;
  final DateTime drawAt;
  final String pool;
  final Money price;
  final String status;
  final String statusLabel;
  final int? orderNumber;
  final Money? prize;

  bool get isWinner => status == 'winner';
}

class WalletBalance {
  const WalletBalance({
    required this.total,
    required this.available,
    required this.winnings,
    required this.locked,
    required this.withdrawable,
  });

  factory WalletBalance.fromJson(Json json) => WalletBalance(
    total: money(json['total']),
    available: money(json['available']),
    winnings: money(json['winnings']),
    locked: money(json['locked']),
    withdrawable: money(json['withdrawable']),
  );

  final Money total;
  final Money available;
  final Money winnings;
  final Money locked;
  final Money withdrawable;

  /// Montant utilisable pour acheter des billets (dépôts + gains).
  Money get spendable => available + winnings;
}

class WalletTransaction {
  const WalletTransaction({
    required this.id,
    required this.reference,
    required this.kind,
    required this.label,
    required this.bucket,
    required this.amount,
    required this.createdAt,
  });

  factory WalletTransaction.fromJson(Json json) => WalletTransaction(
    id: str(json['id']),
    reference: str(json['reference']),
    kind: str(json['kind']),
    label: str(json['kind_label']).isEmpty ? str(json['description']) : str(json['kind_label']),
    bucket: str(json['bucket']),
    amount: money(json['amount']),
    createdAt: requireDate(json['created_at']),
  );

  final String id;
  final String reference;
  final String kind;
  final String label;
  final String bucket;
  final Money amount;
  final DateTime createdAt;
}

abstract final class DepositStatus {
  static const finals = {'confirmed', 'failed', 'expired', 'anomaly'};
}

class Deposit {
  const Deposit({
    required this.id,
    required this.reference,
    required this.amount,
    required this.method,
    required this.status,
    required this.statusLabel,
    this.paymentUrl,
  });

  factory Deposit.fromJson(Json json) => Deposit(
    id: str(json['id']),
    reference: str(json['reference']),
    amount: money(json['amount']),
    method: str(json['method']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    paymentUrl: json['payment_url'] as String?,
  );

  final String id;
  final String reference;
  final Money amount;
  final String method;
  final String status;
  final String statusLabel;
  final String? paymentUrl;

  bool get isFinal => DepositStatus.finals.contains(status);
  bool get isConfirmed => status == 'confirmed';
}

class WithdrawalQuote {
  const WithdrawalQuote({required this.amount, required this.fee, required this.total});

  factory WithdrawalQuote.fromJson(Json json) => WithdrawalQuote(
    amount: money(json['amount']),
    fee: money(json['fee']),
    total: money(json['total']),
  );

  final Money amount;
  final Money fee;
  final Money total;
}

class Withdrawal {
  const Withdrawal({
    required this.id,
    required this.reference,
    required this.amount,
    required this.fee,
    required this.method,
    required this.recipient,
    required this.status,
    required this.statusLabel,
    required this.failureReason,
    required this.createdAt,
    this.queuePosition,
    this.completedAt,
  });

  factory Withdrawal.fromJson(Json json) => Withdrawal(
    id: str(json['id']),
    reference: str(json['reference']),
    amount: money(json['amount']),
    fee: money(json['fee']),
    method: str(json['method']),
    recipient: str(json['recipient']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    failureReason: str(json['failure_reason']),
    createdAt: requireDate(json['created_at']),
    queuePosition: (json['queue_position'] as num?)?.toInt(),
    completedAt: parseDate(json['completed_at']),
  );

  final String id;
  final String reference;
  final Money amount;
  final Money fee;
  final String method;
  final String recipient;
  final String status;
  final String statusLabel;
  final String failureReason;
  final DateTime createdAt;
  final int? queuePosition;
  final DateTime? completedAt;

  bool get isPending => const {'queued', 'sending', 'sent'}.contains(status);
}

class PrizeCheque {
  const PrizeCheque({required this.bank, required this.status, required this.statusLabel});

  factory PrizeCheque.fromJson(Json json) => PrizeCheque(
    bank: str(json['bank']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
  );

  final String bank;
  final String status;
  final String statusLabel;
}

class Prize {
  const Prize({
    required this.id,
    required this.drawId,
    required this.drawName,
    required this.drawMode,
    required this.ticket,
    required this.pool,
    required this.rank,
    required this.amount,
    required this.status,
    required this.statusLabel,
    this.claimDeadline,
    this.cheque,
  });

  factory Prize.fromJson(Json json) => Prize(
    id: str(json['id']),
    drawId: str(json['draw']),
    drawName: str(json['draw_name']),
    drawMode: str(json['draw_mode']),
    ticket: str(json['ticket']),
    pool: str(json['pool']),
    rank: (json['rank'] as num?)?.toInt() ?? 1,
    amount: money(json['amount']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    claimDeadline: parseDate(json['claim_deadline']),
    cheque: json['cheque'] is Json ? PrizeCheque.fromJson(json['cheque'] as Json) : null,
  );

  final String id;
  final String drawId;
  final String drawName;
  final String drawMode;
  final String ticket;
  final String pool;
  final int rank;
  final Money amount;
  final String status;
  final String statusLabel;
  final DateTime? claimDeadline;
  final PrizeCheque? cheque;
}
