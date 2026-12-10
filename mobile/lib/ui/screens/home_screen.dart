import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models/draw.dart';
import '../../state/data_providers.dart';
import '../../state/providers.dart';
import '../format.dart';
import '../widgets/common.dart';
import 'notifications/notifications_screen.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final config = ref.watch(configProvider).value;
    final draws = ref.watch(drawsProvider);
    final loggedIn = ref.watch(isLoggedInProvider);

    Future<void> reload() async {
      ref.invalidate(drawsProvider);
      if (loggedIn) ref.invalidate(walletProvider);
      await ref.read(drawsProvider.future);
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(config?.name ?? 'LotoPreneur'),
        actions: [
          if (loggedIn) const NotificationBell(),
          if (!loggedIn) TextButton(onPressed: () => context.push('/login'), child: Text(l.login)),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: reload,
        child: ListView(
          padding: const EdgeInsets.only(bottom: 24),
          children: [
            if (config != null && config.tagline.isNotEmpty)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: Text(config.tagline, style: Theme.of(context).textTheme.bodyLarge),
              ),
            if (loggedIn) const _WalletCard(),
            AsyncView(
              value: draws,
              onRetry: () => ref.invalidate(drawsProvider),
              builder: (list) {
                final upcoming =
                    list
                        .where(
                          (d) => d.status == DrawStatus.open || d.status == DrawStatus.scheduled,
                        )
                        .toList()
                      ..sort((a, b) => a.drawAt.compareTo(b.drawAt));
                final pending = list
                    .where(
                      (d) => const {
                        DrawStatus.closed,
                        DrawStatus.decisionRequired,
                        DrawStatus.drawing,
                        DrawStatus.pendingValidation,
                      }.contains(d.status),
                    )
                    .toList();
                final results = list.where((d) => d.isPublished).toList()
                  ..sort((a, b) => b.drawAt.compareTo(a.drawAt));
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SectionTitle(l.homeUpcoming),
                    if (upcoming.isEmpty && pending.isEmpty)
                      EmptyView(message: l.homeNoDraw, icon: Icons.event_busy),
                    for (final draw in [...upcoming, ...pending]) DrawCard(draw: draw),
                    if (results.isNotEmpty) SectionTitle(l.homeResults),
                    for (final draw in results.take(5)) DrawCard(draw: draw),
                  ],
                );
              },
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: OutlinedButton.icon(
                onPressed: () => context.push('/impact'),
                icon: const Icon(Icons.insights_outlined),
                label: Text(l.impactTitle),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _WalletCard extends ConsumerWidget {
  const _WalletCard();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final wallet = ref.watch(walletProvider);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
      child: Card(
        child: ListTile(
          leading: const Icon(Icons.account_balance_wallet_outlined),
          title: Text(l.walletTitle),
          subtitle: Text(wallet.value == null ? '…' : context.money(wallet.value!.total)),
          trailing: FilledButton.tonal(
            onPressed: () => context.push('/wallet/deposit'),
            child: Text(l.deposit),
          ),
          onTap: () => context.go('/wallet'),
        ),
      ),
    );
  }
}

class DrawCard extends StatelessWidget {
  const DrawCard({required this.draw, super.key});

  final Draw draw;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final theme = Theme.of(context);
    final prize = draw.prizeType == 'fixed' && draw.prizeAmount != null
        ? l.prizeFixed(context.money(draw.prizeAmount!))
        : l.prizePercent(draw.prizePercent ?? '');
    final tone = switch (draw.status) {
      DrawStatus.open => StatusTone.success,
      DrawStatus.published => StatusTone.neutral,
      DrawStatus.cancelled => StatusTone.error,
      _ => StatusTone.warning,
    };
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Card(
        child: InkWell(
          borderRadius: BorderRadius.circular(12),
          onTap: () =>
              context.push(draw.isPublished ? '/draws/${draw.id}/results' : '/draws/${draw.id}'),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(child: Text(draw.name, style: theme.textTheme.titleMedium)),
                    StatusChip(label: draw.statusLabel, tone: tone),
                  ],
                ),
                const SizedBox(height: 6),
                Text('${draw.drawModeLabel} · ${l.ticketPrice(context.money(draw.ticketPrice))}'),
                Text(prize),
                const SizedBox(height: 6),
                if (draw.isOnSale)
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
                  )
                else
                  Text(
                    l.drawAt(context.dateTime(draw.drawAt)),
                    style: TextStyle(color: theme.colorScheme.outline),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
