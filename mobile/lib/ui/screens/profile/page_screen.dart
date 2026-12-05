import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../widgets/common.dart';
import '../fund/labels.dart';
import '../shell.dart';

/// Page éditable du site (CGU, Règlement, Jeu responsable…).
class PageScreen extends ConsumerWidget {
  const PageScreen({required this.slug, super.key});

  final String slug;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final page = ref.watch(pageProvider(slug));
    return DemoScaffold(
      title: page.value?.title ?? '',
      body: AsyncView(
        value: page,
        onRetry: () => ref.invalidate(pageProvider(slug)),
        builder: (page) => SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: SelectableText(plainMarkdown(page.body)),
        ),
      ),
    );
  }
}
