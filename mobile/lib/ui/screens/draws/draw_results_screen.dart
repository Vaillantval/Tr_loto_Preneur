import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

/// Résultats publiés : gagnants par pool (pseudonymes), montants et accès à la preuve.
class DrawResultsScreen extends ConsumerWidget {
  const DrawResultsScreen({required this.id, super.key});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final results = ref.watch(drawResultsProvider(id));
    final draw = ref.watch(drawProvider(id)).value;
    return DemoScaffold(
      title: draw?.name ?? l.resultsTitle,
      body: AsyncView(
        value: results,
        onRetry: () => ref.invalidate(drawResultsProvider(id)),
        builder: (results) {
          // Départements avec des ventes d'abord, puis les autres.
          final pools = [
            ...results.pools.where((p) => p.ticketsSold > 0),
            ...results.pools.where((p) => p.ticketsSold == 0),
          ];
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (results.publishedAt != null)
                Text(l.publishedOn(context.dateTime(results.publishedAt!))),
              const SizedBox(height: 8),
              FilledButton.tonalIcon(
                onPressed: () => context.push('/draws/$id/proof'),
                icon: const Icon(Icons.verified_outlined),
                label: Text(l.proofTitle),
              ),
              for (final pool in pools) ...[
                SectionTitle(pool.label),
                InfoRow(l.ticketsSold, '${pool.ticketsSold}'),
                if (pool.prizeTotal != null) InfoRow(l.prizeTotal, context.money(pool.prizeTotal!)),
                ...() {
                  final winners = results.winners.where((w) => w.pool == pool.key).toList();
                  if (winners.isEmpty) {
                    return [
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 8),
                        child: Text(pool.ticketsSold == 0 ? l.noTicketsSold : pool.statusLabel),
                      ),
                    ];
                  }
                  return [
                    for (final w in winners)
                      Card(
                        child: ListTile(
                          leading: CircleAvatar(child: Text('${w.rank}')),
                          title: Text(w.ticket),
                          subtitle: Text(l.winnerLine(w.orderNumber ?? 0, w.player)),
                          trailing: Text(
                            context.money(w.amount),
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                        ),
                      ),
                  ];
                }(),
              ],
            ],
          );
        },
      ),
    );
  }
}
