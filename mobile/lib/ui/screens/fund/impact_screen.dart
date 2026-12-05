import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

/// Tableau de bord public : uniquement des agrégats, aucune donnée personnelle.
class ImpactScreen extends ConsumerWidget {
  const ImpactScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    return DemoScaffold(
      title: l.impactTitle,
      body: AsyncView(
        value: ref.watch(impactProvider),
        onRetry: () => ref.invalidate(impactProvider),
        builder: (impact) {
          final tiles = [
            (Icons.confirmation_number_outlined, '${impact.ticketsSold}', l.impactTickets),
            (Icons.savings_outlined, context.money(impact.fundCollected), l.impactFund),
            (Icons.rocket_launch_outlined, '${impact.projectsFunded}', l.impactProjects),
            (Icons.payments_outlined, context.money(impact.amountDisbursed), l.impactDisbursed),
            (Icons.groups_outlined, '${impact.jobsDeclared}', l.impactJobs),
            (Icons.emoji_events_outlined, context.money(impact.prizesPaid), l.impactPrizes),
          ];
          // Deux colonnes dont la hauteur suit le contenu (polices système agrandies).
          return LayoutBuilder(
            builder: (context, constraints) {
              final width = (constraints.maxWidth - 32 - 8) / 2;
              return SingleChildScrollView(
                padding: const EdgeInsets.all(16),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final (icon, value, label) in tiles)
                      SizedBox(
                        width: width,
                        child: Card(
                          margin: EdgeInsets.zero,
                          child: Padding(
                            padding: const EdgeInsets.all(12),
                            child: Column(
                              children: [
                                Icon(icon, color: Theme.of(context).colorScheme.primary),
                                const SizedBox(height: 8),
                                Text(
                                  value,
                                  textAlign: TextAlign.center,
                                  style: Theme.of(context).textTheme.titleLarge,
                                ),
                                Text(label, textAlign: TextAlign.center),
                              ],
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}
