import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/commerce.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

/// Attend le statut final d'un dépôt (webhook ou vérification PlopPlop côté serveur).
class DepositStatusScreen extends ConsumerStatefulWidget {
  const DepositStatusScreen({
    required this.depositId,
    this.orderId,
    this.pollInterval = const Duration(seconds: 3),
    this.timeout = const Duration(minutes: 2),
    super.key,
  });

  final String depositId;
  final String? orderId;
  final Duration pollInterval;
  final Duration timeout;

  @override
  ConsumerState<DepositStatusScreen> createState() => _DepositStatusScreenState();
}

class _DepositStatusScreenState extends ConsumerState<DepositStatusScreen> {
  Deposit? _deposit;
  Order? _order;
  Object? _error;
  bool _timedOut = false;
  Timer? _timer;
  late DateTime _deadline;

  @override
  void initState() {
    super.initState();
    _deadline = DateTime.now().add(widget.timeout);
    _poll();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _poll() async {
    try {
      final deposit = await ref.read(walletRepositoryProvider).getDeposit(widget.depositId);
      Order? order;
      if (deposit.isConfirmed && widget.orderId != null) {
        order = await ref.read(drawRepositoryProvider).getOrder(widget.orderId!);
      }
      if (!mounted) return;
      setState(() {
        _deposit = deposit;
        _order = order;
        _error = null;
      });
      final orderSettled = widget.orderId == null || order == null || !order.awaitsPayment;
      if (deposit.isFinal && orderSettled) {
        ref
          ..invalidate(walletProvider)
          ..invalidate(ticketsProvider)
          ..invalidate(transactionsProvider);
        return;
      }
    } catch (error) {
      if (mounted) setState(() => _error = error);
    }
    if (!mounted) return;
    if (DateTime.now().isAfter(_deadline)) {
      setState(() => _timedOut = true);
      return;
    }
    _timer = Timer(widget.pollInterval, _poll);
  }

  void _retry() {
    setState(() {
      _timedOut = false;
      _error = null;
    });
    _deadline = DateTime.now().add(widget.timeout);
    _poll();
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final deposit = _deposit;
    final order = _order;
    final confirmed = deposit?.isConfirmed ?? false;
    final failed = deposit != null && deposit.isFinal && !confirmed;
    final waiting = !confirmed && !failed;

    Widget body;
    if (waiting && !_timedOut) {
      body = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const CircularProgressIndicator(),
          const SizedBox(height: 16),
          Text(l.paymentChecking, textAlign: TextAlign.center),
          if (_error != null) ...[
            const SizedBox(height: 8),
            Text(errorMessage(context, _error!), textAlign: TextAlign.center),
          ],
        ],
      );
    } else if (waiting) {
      body = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.hourglass_bottom, size: 56),
          const SizedBox(height: 16),
          Text(l.paymentPending, textAlign: TextAlign.center),
          const SizedBox(height: 16),
          OutlinedButton(onPressed: _retry, child: Text(l.checkAgain)),
        ],
      );
    } else if (confirmed) {
      body = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.check_circle, size: 64, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 16),
          Text(l.paymentConfirmed(context.money(deposit!.amount)), textAlign: TextAlign.center),
          if (order != null) ...[
            const SizedBox(height: 12),
            Text(
              order.isPaid
                  ? l.orderPaidBody(order.quantity, order.tickets.join('\n'))
                  : (order.failureReason.isEmpty ? order.statusLabel : order.failureReason),
              textAlign: TextAlign.center,
            ),
          ],
        ],
      );
    } else {
      body = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.error_outline, size: 64, color: Theme.of(context).colorScheme.error),
          const SizedBox(height: 16),
          Text(l.paymentFailed(deposit!.statusLabel), textAlign: TextAlign.center),
        ],
      );
    }

    return DemoScaffold(
      title: l.paymentTitle,
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            Expanded(child: Center(child: body)),
            if (!waiting || _timedOut) ...[
              if (order != null && order.isPaid)
                FilledButton(onPressed: () => context.go('/tickets'), child: Text(l.myTickets))
              else
                FilledButton(onPressed: () => context.go('/wallet'), child: Text(l.walletTitle)),
              const SizedBox(height: 8),
              OutlinedButton(onPressed: () => context.go('/'), child: Text(l.backHome)),
            ],
          ],
        ),
      ),
    );
  }
}
