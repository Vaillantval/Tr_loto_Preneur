import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/api/api_client.dart';
import '../../../data/models/commerce.dart';
import '../../../data/models/draw.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../payment/payment_webview_screen.dart';
import '../shell.dart';

class DrawDetailScreen extends ConsumerWidget {
  const DrawDetailScreen({required this.id, super.key});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final draw = ref.watch(drawProvider(id));
    return DemoScaffold(
      title: draw.value?.name ?? l.drawTitle,
      body: AsyncView(
        value: draw,
        onRetry: () => ref.invalidate(drawProvider(id)),
        builder: (draw) => RefreshIndicator(
          onRefresh: () => ref.refresh(drawProvider(id).future),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              _Summary(draw: draw),
              if (draw.isOnSale) ...[const SizedBox(height: 16), BuyPanel(draw: draw)],
              if (draw.isPublished) ...[
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: () => context.push('/draws/$id/results'),
                  icon: const Icon(Icons.emoji_events_outlined),
                  label: Text(l.seeResults),
                ),
              ],
              if (draw.pools.length > 1) ...[
                SectionTitle(l.pools),
                for (final pool in draw.pools)
                  ListTile(dense: true, title: Text(pool.label), trailing: Text(pool.statusLabel)),
              ],
              SectionTitle(l.transparency),
              Text(l.transparencyBody),
              const SizedBox(height: 8),
              InfoRow(l.configHash, draw.configHash.isEmpty ? '—' : draw.configHash),
              if (!draw.isPhysical)
                InfoRow(l.seedCommitment, draw.seedCommitment.isEmpty ? '—' : draw.seedCommitment),
              if (draw.drandRound != null) InfoRow(l.drandRound, '${draw.drandRound}'),
            ],
          ),
        ),
      ),
    );
  }
}

class _Summary extends StatelessWidget {
  const _Summary({required this.draw});

  final Draw draw;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final prize = draw.prizeType == 'fixed' && draw.prizeAmount != null
        ? l.prizeFixed(context.money(draw.prizeAmount!))
        : l.prizePercent(draw.prizePercent ?? '');
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(child: Text(draw.drawModeLabel)),
                StatusChip(label: draw.statusLabel),
              ],
            ),
            const Divider(),
            InfoRow(l.ticketPriceLabel, context.money(draw.ticketPrice)),
            InfoRow(l.prize, prize),
            InfoRow(l.winners, '${draw.winnersCount}'),
            InfoRow(l.geoMode, draw.geoModeLabel),
            InfoRow(l.salesClose, context.dateTime(draw.salesCloseAt)),
            InfoRow(l.drawDate, context.dateTime(draw.drawAt)),
            if (draw.maxTicketsPerPlayer > 0) InfoRow(l.maxTickets, '${draw.maxTicketsPerPlayer}'),
            if (draw.isPhysical && draw.location.isNotEmpty) InfoRow(l.location, draw.location),
            if (draw.isPhysical && draw.witnesses.isNotEmpty) InfoRow(l.witnesses, draw.witnesses),
            if (draw.broadcastUrl.isNotEmpty)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  onPressed: () =>
                      launchUrl(Uri.parse(draw.broadcastUrl), mode: LaunchMode.externalApplication),
                  icon: const Icon(Icons.live_tv),
                  label: Text(l.watchLive),
                ),
              ),
            if (draw.isOnSale) ...[
              const SizedBox(height: 8),
              Row(
                children: [
                  const Icon(Icons.timer_outlined, size: 18),
                  const SizedBox(width: 6),
                  Text('${l.salesCloseIn} '),
                  Countdown(
                    until: draw.salesCloseAt,
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Choix de la quantité (et du département si libre), puis achat.
class BuyPanel extends ConsumerStatefulWidget {
  const BuyPanel({required this.draw, super.key});

  final Draw draw;

  @override
  ConsumerState<BuyPanel> createState() => _BuyPanelState();
}

class _BuyPanelState extends ConsumerState<BuyPanel> {
  int _quantity = 1;
  String? _department;
  String? _method;
  bool _busy = false;

  /// Une clé par intention d'achat : un nouvel essai réseau ne crée pas de double commande.
  String _idempotencyKey = ApiClient.newIdempotencyKey();

  void _changed(VoidCallback update) => setState(() {
    update();
    _idempotencyKey = ApiClient.newIdempotencyKey();
  });

  Future<void> _buy() async {
    final l = context.l10n;
    final loggedIn = ref.read(isLoggedInProvider);
    if (!requireLogin(context, loggedIn, '/draws/${widget.draw.id}')) return;
    final user = ref.read(sessionProvider).value!;
    if (user.isSelfExcluded) {
      context.showMessage(l.selfExcludedBlocked, error: true);
      return;
    }
    setState(() => _busy = true);
    try {
      final order = await ref
          .read(drawRepositoryProvider)
          .order(
            drawId: widget.draw.id,
            quantity: _quantity,
            idempotencyKey: _idempotencyKey,
            department: widget.draw.freeDepartmentChoice ? _department : null,
            paymentMethod: _method,
          );
      _idempotencyKey = ApiClient.newIdempotencyKey();
      ref
        ..invalidate(walletProvider)
        ..invalidate(ticketsProvider);
      if (!mounted) return;
      await _handleOrder(order);
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _handleOrder(Order order) async {
    final l = context.l10n;
    if (order.isPaid) {
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          icon: const Icon(Icons.check_circle_outline, size: 40),
          title: Text(l.orderPaidTitle),
          content: Text(l.orderPaidBody(order.quantity, order.tickets.join('\n'))),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: Text(l.close)),
            FilledButton(
              onPressed: () {
                Navigator.pop(context);
                context.go('/tickets');
              },
              child: Text(l.myTickets),
            ),
          ],
        ),
      );
      return;
    }
    final payment = order.payment;
    if (order.awaitsPayment && payment?.paymentUrl != null) {
      await context.push(
        '/payment',
        extra: PaymentArgs(
          depositId: payment!.depositId,
          url: payment.paymentUrl!,
          orderId: order.id,
        ),
      );
      return;
    }
    context.showMessage(
      order.failureReason.isEmpty ? order.statusLabel : order.failureReason,
      error: true,
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final draw = widget.draw;
    final config = ref.watch(configProvider).value;
    final loggedIn = ref.watch(isLoggedInProvider);
    final wallet = loggedIn ? ref.watch(walletProvider).value : null;
    final user = ref.watch(sessionProvider).value;
    final departments = ref.watch(departmentsProvider).value ?? const [];
    final total = draw.ticketPrice * _quantity;
    final max = draw.maxTicketsPerPlayer > 0 ? draw.maxTicketsPerPlayer : 20;
    final missing = wallet == null || wallet.spendable >= total ? null : total - wallet.spendable;
    final methods = config?.paymentMethods ?? const <String>[];

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l.buyTickets, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: Text(l.quantity)),
                IconButton.outlined(
                  tooltip: l.less,
                  onPressed: _quantity > 1 ? () => _changed(() => _quantity--) : null,
                  icon: const Icon(Icons.remove),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Text('$_quantity', style: Theme.of(context).textTheme.titleLarge),
                ),
                IconButton.outlined(
                  tooltip: l.more,
                  onPressed: _quantity < max ? () => _changed(() => _quantity++) : null,
                  icon: const Icon(Icons.add),
                ),
              ],
            ),
            if (draw.freeDepartmentChoice) ...[
              const SizedBox(height: 12),
              DropdownButtonFormField<String>(
                initialValue: _department ?? user?.department,
                isExpanded: true,
                decoration: InputDecoration(labelText: l.playDepartment),
                items: [
                  for (final d in departments) DropdownMenuItem(value: d.code, child: Text(d.name)),
                ],
                onChanged: (v) => _changed(() => _department = v),
              ),
            ] else if (draw.isDepartmental && user?.department != null) ...[
              const SizedBox(height: 8),
              Text(
                l.playsInResidence(
                  departments.where((d) => d.code == user!.department).firstOrNull?.name ??
                      user!.department!,
                ),
              ),
            ],
            const Divider(height: 24),
            InfoRow(l.total, context.money(total)),
            if (wallet != null) InfoRow(l.walletBalance, context.money(wallet.spendable)),
            if (missing != null) ...[
              const SizedBox(height: 8),
              Text(l.missingAmount(context.money(missing))),
              const SizedBox(height: 8),
              DropdownButtonFormField<String>(
                initialValue: _method,
                isExpanded: true,
                decoration: InputDecoration(labelText: l.paymentMethod),
                items: [
                  for (final m in methods) DropdownMenuItem(value: m, child: Text(methodLabel(m))),
                ],
                onChanged: (v) => _changed(() => _method = v),
              ),
            ],
            const SizedBox(height: 16),
            BusyButton(
              label: missing == null ? l.buyFor(context.money(total)) : l.payAndBuy,
              busy: _busy,
              onPressed: missing != null && _method == null && methods.isNotEmpty ? null : _buy,
            ),
          ],
        ),
      ),
    );
  }
}
