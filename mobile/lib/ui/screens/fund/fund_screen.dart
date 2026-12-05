import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/fund.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

class FundScreen extends ConsumerWidget {
  const FundScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: Text(l.fundTitle),
          actions: [
            IconButton(
              tooltip: l.impactTitle,
              icon: const Icon(Icons.insights_outlined),
              onPressed: () => context.push('/impact'),
            ),
          ],
          bottom: TabBar(
            tabs: [
              Tab(text: l.fundCalls),
              Tab(text: l.myApplications),
              Tab(text: l.stories),
            ],
          ),
        ),
        body: const TabBarView(children: [_Calls(), _MyApplications(), _Stories()]),
      ),
    );
  }
}

class _Calls extends ConsumerWidget {
  const _Calls();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    return AsyncView(
      value: ref.watch(fundCallsProvider),
      onRetry: () => ref.invalidate(fundCallsProvider),
      builder: (calls) => RefreshIndicator(
        onRefresh: () => ref.refresh(fundCallsProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(l.fundIntro),
            const SizedBox(height: 8),
            if (calls.isEmpty) EmptyView(message: l.noCalls),
            for (final call in calls)
              Card(
                child: ListTile(
                  onTap: () => context.push('/fund/calls/${call.id}'),
                  title: Text(call.title),
                  subtitle: Text(
                    '${context.date(call.opensAt)} → ${context.date(call.closesAt)}\n'
                    '${l.capPerProject(context.money(call.maxAmountPerProject))}',
                  ),
                  isThreeLine: true,
                  trailing: StatusChip(
                    label: call.isOpen ? l.open : l.closed,
                    tone: call.isOpen ? StatusTone.success : StatusTone.neutral,
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _MyApplications extends ConsumerWidget {
  const _MyApplications();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    if (!ref.watch(isLoggedInProvider)) return const LoginRequired(from: '/fund');
    return AsyncView(
      value: ref.watch(myApplicationsProvider),
      onRetry: () => ref.invalidate(myApplicationsProvider),
      builder: (apps) => RefreshIndicator(
        onRefresh: () => ref.refresh(myApplicationsProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (apps.isEmpty) EmptyView(message: l.noApplications),
            for (final app in apps) ApplicationTile(application: app),
          ],
        ),
      ),
    );
  }
}

class ApplicationTile extends StatelessWidget {
  const ApplicationTile({required this.application, super.key});

  final FundApplication application;

  @override
  Widget build(BuildContext context) {
    final tone = switch (application.status) {
      'eligible' || 'scored' || 'selected' || 'funded' || 'follow_up' => StatusTone.success,
      'ineligible' || 'rejected' => StatusTone.error,
      'draft' => StatusTone.neutral,
      _ => StatusTone.warning,
    };
    return Card(
      child: ListTile(
        onTap: () => context.push('/fund/applications/${application.id}'),
        title: Text(application.projectName),
        subtitle: Text(context.money(application.amountRequested)),
        trailing: StatusChip(label: application.statusLabel, tone: tone),
      ),
    );
  }
}

class _Stories extends ConsumerWidget {
  const _Stories();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    return AsyncView(
      value: ref.watch(storiesProvider),
      onRetry: () => ref.invalidate(storiesProvider),
      builder: (stories) => ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (stories.isEmpty) EmptyView(message: l.noStories, icon: Icons.auto_stories_outlined),
          for (final story in stories)
            Card(
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: () => context.push('/fund/stories/${story.id}', extra: story),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (story.photo != null)
                      AspectRatio(
                        aspectRatio: 16 / 9,
                        child: Image.network(
                          story.photo!,
                          fit: BoxFit.cover,
                          errorBuilder: (_, _, _) => const SizedBox.shrink(),
                        ),
                      ),
                    Padding(
                      padding: const EdgeInsets.all(16),
                      child: Text(story.title, style: Theme.of(context).textTheme.titleMedium),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}
