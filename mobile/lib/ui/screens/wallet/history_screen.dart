import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/commerce.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../../widgets/paged_list.dart';

class HistoryScreen extends ConsumerWidget {
  const HistoryScreen({this.initialTab = 0, super.key});

  final int initialTab;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final repo = ref.watch(walletRepositoryProvider);
    return DefaultTabController(
      length: 2,
      initialIndex: initialTab,
      child: Scaffold(
        appBar: AppBar(
          title: Text(l.history),
          bottom: TabBar(
            tabs: [
              Tab(text: l.transactions),
              Tab(text: l.myWithdrawals),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            PagedList<WalletTransaction>(
              load: (next) => repo.transactions(next: next),
              emptyMessage: l.noTransactions,
              itemBuilder: (context, tx) => ListTile(
                title: Text(tx.label),
                subtitle: Text('${context.dateTime(tx.createdAt)}\n${tx.reference}'),
                isThreeLine: true,
                trailing: Text(
                  '${tx.amount.isNegative ? '' : '+'}${context.money(tx.amount)}',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: tx.amount.isNegative
                        ? Theme.of(context).colorScheme.error
                        : Theme.of(context).colorScheme.primary,
                  ),
                ),
              ),
            ),
            PagedList<Withdrawal>(
              load: (next) => repo.withdrawals(next: next),
              emptyMessage: l.noWithdrawals,
              itemBuilder: (context, w) => Card(
                child: ListTile(
                  title: Text('${context.money(w.amount)} · ${methodLabel(w.method)}'),
                  subtitle: Text(
                    [
                      context.dateTime(w.createdAt),
                      l.feesValue(context.money(w.fee)),
                      w.recipient,
                      if (w.queuePosition != null) l.queuePosition(w.queuePosition!),
                      if (w.failureReason.isNotEmpty) w.failureReason,
                    ].join('\n'),
                  ),
                  trailing: StatusChip(
                    label: w.statusLabel,
                    tone: switch (w.status) {
                      'succeeded' => StatusTone.success,
                      'failed' || 'cancelled' => StatusTone.error,
                      _ => StatusTone.warning,
                    },
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
