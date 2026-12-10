import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../notifications/notifications_screen.dart';
import '../shell.dart';

const selfExclusionDays = [7, 30, 90, 180, 365];

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  Future<void> _changeLanguage(BuildContext context, WidgetRef ref, String code) async {
    await ref.read(languageProvider.notifier).set(code);
    if (!ref.read(isLoggedInProvider)) return;
    try {
      final user = await ref.read(profileRepositoryProvider).update({'preferred_language': code});
      ref.read(sessionProvider.notifier).setUser(user);
    } catch (_) {
      // La langue de l'app change même hors ligne ; le profil sera mis à jour plus tard.
    }
  }

  Future<void> _selfExclude(BuildContext context, WidgetRef ref) async {
    final l = context.l10n;
    final days = await showDialog<int>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text(l.selfExclusion),
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Text(l.selfExclusionWarning),
          ),
          for (final d in selfExclusionDays)
            SimpleDialogOption(onPressed: () => Navigator.pop(context, d), child: Text(l.days(d))),
        ],
      ),
    );
    if (days == null || !context.mounted) return;
    try {
      await ref.read(profileRepositoryProvider).selfExclude(days);
      await ref.read(sessionProvider.notifier).refreshUser();
      if (context.mounted) context.showMessage(l.selfExclusionDone);
    } catch (error) {
      if (context.mounted) context.showMessage(errorMessage(context, error), error: true);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final user = ref.watch(sessionProvider).value;
    final language = ref.watch(languageProvider);
    final config = ref.watch(configProvider).value;
    final pages = ref.watch(pagesProvider).value ?? const [];
    final departments = ref.watch(departmentsProvider).value ?? const [];

    return Scaffold(
      appBar: AppBar(title: Text(l.navProfile)),
      body: ListView(
        children: [
          if (user == null)
            const Padding(
              padding: EdgeInsets.all(16),
              child: LoginRequired(from: '/profile'),
            )
          else ...[
            ListTile(
              leading: const CircleAvatar(child: Icon(Icons.person)),
              title: Text(user.fullName),
              subtitle: Text('+${user.phoneNumber}'),
            ),
            if (user.department != null)
              ListTile(
                leading: const Icon(Icons.place_outlined),
                title: Text(l.department),
                subtitle: Text(
                  departments.where((d) => d.code == user.department).firstOrNull?.name ??
                      user.department!,
                ),
              ),
            ListTile(
              leading: const Icon(Icons.verified_user_outlined),
              title: Text(l.kycLevel),
              subtitle: Text(l.kycLevelValue(user.kycLevel)),
            ),
            if (user.isSelfExcluded)
              ListTile(
                leading: const Icon(Icons.block),
                title: Text(l.selfExcludedUntil(context.date(user.selfExcludedUntil!))),
              ),
          ],
          const Divider(),
          ListTile(
            leading: const Icon(Icons.language),
            title: Text(l.language),
            trailing: DropdownButton<String>(
              value: language,
              underline: const SizedBox.shrink(),
              items: [
                for (final lang in config?.languages ?? const [])
                  if (LanguageNotifier.supported.contains(lang.code))
                    DropdownMenuItem(value: lang.code, child: Text(lang.name)),
              ],
              onChanged: (code) {
                if (code != null) _changeLanguage(context, ref, code);
              },
            ),
          ),
          for (final page in pages)
            ListTile(
              leading: const Icon(Icons.article_outlined),
              title: Text(page.title),
              onTap: () => context.push('/pages/${page.slug}'),
            ),
          if (user != null) ...[
            const Divider(),
            ListTile(
              leading: const Icon(Icons.notifications_outlined),
              title: Text(l.notifications),
              subtitle: Text(l.notificationSettingsHelp),
              onTap: () => showModalBottomSheet<void>(
                context: context,
                builder: (_) => const NotificationPreferencesSheet(),
              ),
            ),
            ListTile(
              leading: const Icon(Icons.self_improvement),
              title: Text(l.selfExclusion),
              subtitle: Text(l.selfExclusionHelp),
              onTap: () => _selfExclude(context, ref),
            ),
            ListTile(
              leading: const Icon(Icons.logout),
              title: Text(l.logout),
              onTap: () async {
                await ref.read(sessionProvider.notifier).logout();
                if (context.mounted) context.go('/');
              },
            ),
          ],
          if (config != null && config.contact.values.any((v) => v.isNotEmpty)) ...[
            const Divider(),
            SectionTitle(l.contact),
            for (final entry in config.contact.entries)
              if (entry.value.isNotEmpty)
                ListTile(
                  dense: true,
                  title: Text(entry.value),
                  leading: Icon(switch (entry.key) {
                    'phone' => Icons.phone,
                    'whatsapp' => Icons.chat,
                    'email' => Icons.email_outlined,
                    _ => Icons.place_outlined,
                  }),
                ),
          ],
        ],
      ),
    );
  }
}
