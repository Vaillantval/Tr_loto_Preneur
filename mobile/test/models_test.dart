import 'package:flutter/painting.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/core/money.dart';
import 'package:lotopreneur/data/models/commerce.dart';
import 'package:lotopreneur/data/models/config.dart';
import 'package:lotopreneur/data/models/draw.dart';
import 'package:lotopreneur/data/models/fund.dart';
import 'package:lotopreneur/data/models/json.dart';
import 'package:lotopreneur/data/models/user.dart';

import 'helpers/fake_backend.dart';

Json body(String name) => fixtureBody(name) as Json;
List<Json> results(String name) => (body(name)['results'] as List).cast<Json>();

void main() {
  test('configuration de l’opérateur', () {
    final config = SiteConfig.fromJson(body('config'));
    expect(config.name, 'LotoPreneur');
    expect(config.primaryColor, const Color(0xFF0B6E4F));
    expect(config.demoMode, isTrue);
    expect(config.paymentMethods, containsAll(['moncash', 'natcash']));
    expect(config.withdrawalMin, Money.parse('100'));
    expect(config.app.minVersion, '1.0.0');
    expect(config.languages.map((l) => l.code), ['fr', 'ht', 'en']);
    expect(parseColor('#zz', const Color(0xFF000000)), const Color(0xFF000000));
  });

  test('inscription et connexion', () {
    final auth = AuthResult.fromJson(body('register'));
    expect(auth.user.fullName, 'Wilda Jeanty');
    expect(auth.user.department, 'OUE');
    expect(auth.user.isSelfExcluded, isFalse);
    expect(auth.otpRequired, isFalse);
    expect(auth.tokens.access, isNotEmpty);
  });

  test('tirages : liste, détail, résultats, preuve', () {
    final draws = results('draws').map(Draw.fromJson).toList();
    expect(draws, hasLength(2));
    expect(draws.first.isPhysical, isTrue);
    final detail = Draw.fromJson(body('draw_detail'));
    expect(detail.ticketPrice, Money.parse('25'));
    expect(detail.pools, hasLength(10));
    expect(detail.isDepartmental, isTrue);
    expect(detail.freeDepartmentChoice, isFalse);
    expect(detail.configHash, hasLength(64));
    final res = DrawResults.fromJson(body('draw_results'));
    expect(res.winners.single.orderNumber, isNotNull);
    expect(res.winners.single.player, hasLength(12));
    final oue = res.pools.firstWhere((p) => p.key == 'OUE');
    expect(oue.ticketsSold, 20);
    final proof = DrawProof(body('draw_proof'));
    expect(proof.isPhysical, isFalse);
    expect(proof.seedSecret, hasLength(64));
    expect(proof.drand['round'], isA<int>());
    expect(proof.pools, hasLength(10));
  });

  test('commandes, billets et gains', () {
    final direct = Order.fromJson(body('order_create'));
    expect(direct.isPaid, isTrue);
    expect(direct.tickets, hasLength(3));
    expect(direct.amount, Money.parse('75'));
    final pending = Order.fromJson(pendingOrder);
    expect(pending.awaitsPayment, isTrue);
    expect(pending.payment!.paymentUrl, contains('/paiement/demo/'));
    final paid = Order.fromJson(body('order_pending_detail'));
    expect(paid.isPaid, isTrue);
    expect(paid.tickets, hasLength(17));
    final tickets = results('tickets_after').map(Ticket.fromJson).toList();
    final winner = tickets.firstWhere((t) => t.isWinner);
    expect(winner.prize, Money.parse('250'));
    final prize = Prize.fromJson(results('prizes').single);
    expect(prize.status, 'credited');
    expect(prize.cheque, isNull);
    expect(prize.claimDeadline, isNotNull);
  });

  test('wallet, dépôts et retraits', () {
    final wallet = WalletBalance.fromJson(body('wallet_after'));
    expect(wallet.winnings, Money.parse('250'));
    expect(wallet.spendable, Money.parse('250'));
    final txs = results('transactions').map(WalletTransaction.fromJson).toList();
    expect(txs.first.kind, 'prize');
    expect(txs[1].amount.isNegative, isTrue);
    expect(Deposit.fromJson(body('deposit_create')).isFinal, isFalse);
    expect(Deposit.fromJson(body('deposit_detail')).isConfirmed, isTrue);
    final quote = WithdrawalQuote.fromJson(body('wd_quote'));
    expect(quote.total, quote.amount + quote.fee);
    final withdrawal = Withdrawal.fromJson(body('wd_create'));
    expect(withdrawal.isPending, isTrue);
    expect(withdrawal.queuePosition, 1);
    expect(withdrawal.recipient, contains('••••'));
  });

  test('profil KYC', () {
    final kyc = KycStatus.fromJson(body('me_kyc'));
    expect(kyc.level, 0);
    expect(kyc.status, 'none');
  });

  test('Fonds : appel, candidature, impact', () {
    final call = FundCall.fromJson(sampleCall);
    expect(call.isOpen, isTrue);
    expect(call.maxAmountPerProject, Money.parse('150000'));
    expect(call.criteria.first.maxPoints, 10);
    final app = FundApplication.fromJson(sampleApplication);
    expect(app.isDraft, isFalse);
    expect(app.eligibilityReport.single.rule, 'max_amount');
    expect(app.disbursements.single.tranche, 1);
    expect(app.canReport, isTrue);
    final impact = ImpactSummary(body('impact'));
    expect(impact.ticketsSold, greaterThanOrEqualTo(0));
  });
}

const sampleCall = <String, dynamic>{
  'id': 'c1',
  'title': 'Appel 2027 — Ouest',
  'description': 'Financer des micro-entreprises.',
  'description_html': '<p>Financer</p>',
  'departments': ['OUE'],
  'opens_at': '2026-12-01T08:00:00-05:00',
  'closes_at': '2027-01-31T08:00:00-05:00',
  'is_open': true,
  'envelope': '300000.00',
  'max_amount_per_project': '150000.00',
  'sectors': <String>[],
  'required_documents': ['business_plan'],
  'criteria': [
    {'label': 'Viabilité économique', 'weight': '25.00', 'max_points': 10},
  ],
  'conditions': ['Âge minimum'],
};

const sampleApplication = <String, dynamic>{
  'id': 'a1',
  'call': 'c1',
  'department': 'OUE',
  'project_name': 'Boulangerie Lakay',
  'sector': 'agrifood',
  'description': 'Pain',
  'budget_total': '180000.00',
  'amount_requested': '100000.00',
  'use_of_funds': 'Four',
  'jobs_expected': 4,
  'status': 'funded',
  'status_label': 'Financée',
  'eligibility_report': [
    {'rule': 'max_amount', 'label': 'Montant', 'message': 'Trop élevé'},
  ],
  'amount_granted': '100000.00',
  'documents': [
    {'kind': 'business_plan', 'uploaded_at': '2026-12-02T10:00:00-05:00'},
  ],
  'disbursements': [
    {
      'tranche': 1,
      'amount': '60000.00',
      'status': 'paid',
      'status_label': 'Versée',
      'paid_at': '2026-12-03T10:00:00-05:00',
    },
  ],
  'submitted_at': '2026-12-02T10:00:00-05:00',
  'decided_at': null,
  'created_at': '2026-12-01T10:00:00-05:00',
};

/// Commande en attente de paiement (forme relevée sur le backend, solde insuffisant).
const pendingOrder = <String, dynamic>{
  'id': 'o1',
  'reference': 'ORD-05F101825C930872374D',
  'draw': 'd1',
  'pool': 'OUE',
  'quantity': 3,
  'unit_price': '25.00',
  'amount': '75.00',
  'status': 'pending_payment',
  'status_label': 'En attente de paiement',
  'failure_reason': '',
  'tickets': <String>[],
  'payment': {
    'deposit': 'dep1',
    'status': 'pending',
    'payment_url': 'https://demo.lotopreneur.test/paiement/demo/DEP-7B1DE50215FB45DE91D4/',
  },
  'created_at': '2026-12-04T19:04:50.743562-05:00',
  'paid_at': null,
};
