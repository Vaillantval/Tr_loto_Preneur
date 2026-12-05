import 'package:material_ui/material_ui.dart';

import '../../../data/models/fund.dart';
import '../../format.dart';
import '../shell.dart';
import 'labels.dart';

class StoryScreen extends StatelessWidget {
  const StoryScreen({required this.story, super.key});

  final Story story;

  @override
  Widget build(BuildContext context) {
    return DemoScaffold(
      title: context.l10n.stories,
      body: ListView(
        children: [
          if (story.photo != null)
            Image.network(
              story.photo!,
              fit: BoxFit.cover,
              errorBuilder: (_, _, _) => const SizedBox.shrink(),
            ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(story.title, style: Theme.of(context).textTheme.headlineSmall),
                if (story.publishedAt != null)
                  Text(
                    context.date(story.publishedAt!),
                    style: TextStyle(color: Theme.of(context).colorScheme.outline),
                  ),
                const SizedBox(height: 12),
                Text(plainMarkdown(story.body), style: Theme.of(context).textTheme.bodyLarge),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
