import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/commerce.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../../widgets/paged_list.dart';
import '../shell.dart';

class TicketsScreen extends ConsumerWidget {
  const TicketsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    if (!ref.watch(isLoggedInProvider)) {
      return Scaffold(
        appBar: AppBar(title: Text(l.myTickets)),
        body: const LoginRequired(from: '/tickets'),
      );
    }
    final repo = ref.watch(drawRepositoryProvider);
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: Text(l.myTickets),
          bottom: TabBar(
            tabs: [
              Tab(text: l.tickets),
              Tab(text: l.myPrizes),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            PagedList<Ticket>(
              load: (next) => repo.tickets(next: next),
              emptyMessage: l.noTickets,
              itemBuilder: (context, ticket) => TicketTile(ticket: ticket),
            ),
            PagedList<Prize>(
              load: (next) => repo.prizes(next: next),
              emptyMessage: l.noPrizes,
              itemBuilder: (context, prize) => PrizeTile(prize: prize),
            ),
          ],
        ),
      ),
    );
  }
}

class TicketTile extends StatelessWidget {
  const TicketTile({required this.ticket, super.key});

  final Ticket ticket;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final tone = switch (ticket.status) {
      'winner' => StatusTone.success,
      'refunded' => StatusTone.warning,
      'loser' => StatusTone.neutral,
      _ => StatusTone.neutral,
    };
    return Card(
      child: ListTile(
        onTap: () => context.push('/draws/${ticket.drawId}'),
        leading: Icon(
          ticket.isWinner ? Icons.emoji_events : Icons.confirmation_number_outlined,
          color: ticket.isWinner ? Theme.of(context).colorScheme.primary : null,
        ),
        title: Text(ticket.code, style: const TextStyle(fontFamily: 'monospace')),
        subtitle: Text(
          [
            ticket.drawName,
            context.dateTime(ticket.drawAt),
            if (ticket.orderNumber != null) l.orderNumber(ticket.orderNumber!),
          ].join(' · '),
        ),
        trailing: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            StatusChip(label: ticket.statusLabel, tone: tone),
            if (ticket.prize != null) ...[
              const SizedBox(height: 4),
              Text(
                context.money(ticket.prize!),
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class PrizeTile extends StatelessWidget {
  const PrizeTile({required this.prize, super.key});

  final Prize prize;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final cheque = prize.cheque;
    return Card(
      child: ListTile(
        onTap: () => context.push('/draws/${prize.drawId}/results'),
        leading: const Icon(Icons.emoji_events_outlined),
        title: Text('${prize.drawName} — ${context.money(prize.amount)}'),
        subtitle: Text(
          [
            prize.statusLabel,
            if (cheque != null) l.chequeInfo(cheque.bank, cheque.statusLabel),
            if (prize.status == 'declared' && prize.claimDeadline != null)
              l.claimBefore(context.date(prize.claimDeadline!)),
          ].join('\n'),
        ),
        isThreeLine: cheque != null,
      ),
    );
  }
}
