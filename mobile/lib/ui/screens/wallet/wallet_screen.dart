import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

class WalletScreen extends ConsumerWidget {
  const WalletScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    if (!ref.watch(isLoggedInProvider)) {
      return Scaffold(
        appBar: AppBar(title: Text(l.walletTitle)),
        body: const LoginRequired(from: '/wallet'),
      );
    }
    final wallet = ref.watch(walletProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l.walletTitle)),
      body: AsyncView(
        value: wallet,
        onRetry: () => ref.invalidate(walletProvider),
        builder: (wallet) => RefreshIndicator(
          onRefresh: () => ref.refresh(walletProvider.future),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    children: [
                      Text(l.walletTotal),
                      const SizedBox(height: 4),
                      Text(
                        context.money(wallet.total),
                        style: Theme.of(context).textTheme.displaySmall,
                      ),
                      const Divider(height: 32),
                      InfoRow(l.walletAvailable, context.money(wallet.available)),
                      InfoRow(l.walletWinnings, context.money(wallet.winnings)),
                      if (!wallet.locked.isZero)
                        InfoRow(l.walletLocked, context.money(wallet.locked)),
                      InfoRow(l.walletWithdrawable, context.money(wallet.withdrawable)),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: () => context.push('/wallet/deposit'),
                      icon: const Icon(Icons.add),
                      label: Text(l.deposit),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: wallet.withdrawable.isZero
                          ? null
                          : () => context.push('/wallet/withdraw'),
                      icon: const Icon(Icons.call_made),
                      label: Text(l.withdraw),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              ListTile(
                leading: const Icon(Icons.receipt_long_outlined),
                title: Text(l.history),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.push('/wallet/history'),
              ),
              ListTile(
                leading: const Icon(Icons.outbox_outlined),
                title: Text(l.myWithdrawals),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.push('/wallet/history?tab=withdrawals'),
              ),
              ListTile(
                leading: const Icon(Icons.emoji_events_outlined),
                title: Text(l.myPrizes),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.go('/tickets'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
