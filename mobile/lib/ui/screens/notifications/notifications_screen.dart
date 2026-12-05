import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/notification.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../../router.dart';
import '../shell.dart';

/// Notifications reçues dans l'application ; toucher ouvre l'écran concerné.
class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  final _items = <AppNotification>[];
  String? _next;
  Object? _error;
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load({bool more = false}) async {
    try {
      final page = await ref.read(notificationRepositoryProvider).list(next: more ? _next : null);
      if (!mounted) return;
      setState(() {
        if (!more) _items.clear();
        _items.addAll(page.items);
        _next = page.next;
        _loaded = true;
        _error = null;
      });
    } catch (error) {
      if (mounted) setState(() => _error = error);
    }
  }

  Future<void> _open(AppNotification item) async {
    if (!item.isRead) {
      setState(() => _items[_items.indexOf(item)] = item.markRead());
      ref.read(notificationRepositoryProvider).markRead(item.id).ignore();
      ref.invalidate(unreadCountProvider);
    }
    openRoute(GoRouter.of(context), item.route);
  }

  Future<void> _readAll() async {
    await ref.read(notificationRepositoryProvider).markAllRead();
    ref.invalidate(unreadCountProvider);
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final body = !_loaded && _error != null
        ? ErrorView(error: _error!, onRetry: _load)
        : !_loaded
        ? const Center(child: CircularProgressIndicator())
        : RefreshIndicator(
            onRefresh: _load,
            child: _items.isEmpty
                ? ListView(
                    children: [
                      EmptyView(message: l.noNotifications, icon: Icons.notifications_none),
                    ],
                  )
                : ListView.separated(
                    itemCount: _items.length + (_next != null ? 1 : 0),
                    separatorBuilder: (_, _) => const Divider(height: 1),
                    itemBuilder: (context, index) {
                      if (index == _items.length) {
                        _load(more: true);
                        return const Padding(
                          padding: EdgeInsets.all(16),
                          child: Center(child: CircularProgressIndicator()),
                        );
                      }
                      final item = _items[index];
                      return ListTile(
                        onTap: () => _open(item),
                        leading: Icon(
                          item.isRead ? Icons.notifications_none : Icons.notifications_active,
                          color: item.isRead ? null : Theme.of(context).colorScheme.primary,
                        ),
                        title: Text(
                          item.title,
                          style: TextStyle(
                            fontWeight: item.isRead ? FontWeight.normal : FontWeight.bold,
                          ),
                        ),
                        subtitle: Text('${item.body}\n${context.dateTime(item.createdAt)}'),
                        isThreeLine: true,
                      );
                    },
                  ),
          );
    return DemoScaffold(
      title: l.notifications,
      actions: [
        IconButton(
          tooltip: l.markAllRead,
          icon: const Icon(Icons.done_all),
          onPressed: _items.any((n) => !n.isRead) ? _readAll : null,
        ),
      ],
      body: body,
    );
  }
}

/// Cloche avec le nombre de notifications non lues.
class NotificationBell extends ConsumerWidget {
  const NotificationBell({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final unread = ref.watch(unreadCountProvider).value ?? 0;
    return IconButton(
      tooltip: context.l10n.notifications,
      onPressed: () async {
        await context.push('/notifications');
        ref.invalidate(unreadCountProvider);
      },
      icon: Badge(
        isLabelVisible: unread > 0,
        label: Text(unread > 99 ? '99+' : '$unread'),
        child: const Icon(Icons.notifications_outlined),
      ),
    );
  }
}

/// Canaux acceptés pour les notifications non critiques.
class NotificationPreferencesSheet extends ConsumerStatefulWidget {
  const NotificationPreferencesSheet({super.key});

  @override
  ConsumerState<NotificationPreferencesSheet> createState() => _PreferencesState();
}

class _PreferencesState extends ConsumerState<NotificationPreferencesSheet> {
  Future<void> _set(String channel, bool value) async {
    try {
      await ref.read(notificationRepositoryProvider).updatePreferences({channel: value});
      ref.invalidate(notificationPreferencesProvider);
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return SafeArea(
      child: AsyncView(
        value: ref.watch(notificationPreferencesProvider),
        onRetry: () => ref.invalidate(notificationPreferencesProvider),
        builder: (prefs) => ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.symmetric(vertical: 16),
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(l.notifications, style: Theme.of(context).textTheme.titleLarge),
            ),
            SwitchListTile(
              title: Text(l.channelPush),
              value: prefs.push,
              onChanged: (v) => _set('push', v),
            ),
            SwitchListTile(
              title: Text(l.channelEmail),
              value: prefs.email,
              onChanged: (v) => _set('email', v),
            ),
            SwitchListTile(
              title: Text(l.channelSms),
              value: prefs.sms,
              onChanged: (v) => _set('sms', v),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(l.criticalAlwaysSent, style: Theme.of(context).textTheme.bodySmall),
            ),
          ],
        ),
      ),
    );
  }
}
