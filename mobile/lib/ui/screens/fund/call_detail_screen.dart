import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';
import 'labels.dart';

class CallDetailScreen extends ConsumerWidget {
  const CallDetailScreen({required this.id, super.key});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final loggedIn = ref.watch(isLoggedInProvider);
    final mine = loggedIn ? ref.watch(myApplicationsProvider).value : null;
    final existing = mine?.where((a) => a.callId == id).firstOrNull;
    return DemoScaffold(
      title: l.fundCall,
      body: AsyncView(
        value: ref.watch(fundCallProvider(id)),
        onRetry: () => ref.invalidate(fundCallProvider(id)),
        builder: (call) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(call.title, style: Theme.of(context).textTheme.headlineSmall),
            const SizedBox(height: 8),
            Text(plainMarkdown(call.description)),
            const Divider(height: 32),
            InfoRow(
              l.period,
              '${context.dateTime(call.opensAt)} → ${context.dateTime(call.closesAt)}',
            ),
            InfoRow(l.envelope, context.money(call.envelope)),
            InfoRow(l.capPerProjectLabel, context.money(call.maxAmountPerProject)),
            InfoRow(
              l.departments,
              call.departments.isEmpty ? l.allDepartments : call.departments.join(', '),
            ),
            InfoRow(
              l.sectorsLabel,
              call.sectors.isEmpty
                  ? l.allSectors
                  : call.sectors.map((s) => sectorLabel(context, s)).join(', '),
            ),
            if (call.requiredDocuments.isNotEmpty)
              InfoRow(
                l.requiredDocuments,
                call.requiredDocuments.map((d) => documentLabel(context, d)).join(', '),
              ),
            SectionTitle(l.conditions),
            for (final c in call.conditions)
              ListTile(dense: true, leading: const Icon(Icons.check, size: 18), title: Text(c)),
            SectionTitle(l.scoringGrid),
            for (final c in call.criteria)
              ListTile(dense: true, title: Text(c.label), trailing: Text(c.weight)),
            const SizedBox(height: 16),
            if (existing != null)
              OutlinedButton(
                onPressed: () => context.push('/fund/applications/${existing.id}'),
                child: Text(l.seeMyApplication),
              )
            else if (call.isOpen)
              FilledButton(
                onPressed: () {
                  if (requireLogin(context, loggedIn, '/fund/calls/$id')) {
                    context.push('/fund/apply/$id');
                  }
                },
                child: Text(l.apply),
              ),
          ],
        ),
      ),
    );
  }
}
