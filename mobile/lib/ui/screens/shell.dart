import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../format.dart';
import '../widgets/common.dart';

class HomeShell extends StatelessWidget {
  const HomeShell({required this.shell, super.key});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return Scaffold(
      body: Column(
        children: [
          const DemoBanner(),
          Expanded(child: shell),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        onDestinationSelected: (index) =>
            shell.goBranch(index, initialLocation: index == shell.currentIndex),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), label: l.navHome),
          NavigationDestination(
            icon: const Icon(Icons.confirmation_number_outlined),
            label: l.navTickets,
          ),
          NavigationDestination(
            icon: const Icon(Icons.account_balance_wallet_outlined),
            label: l.navWallet,
          ),
          NavigationDestination(icon: const Icon(Icons.lightbulb_outline), label: l.navFund),
          NavigationDestination(icon: const Icon(Icons.person_outline), label: l.navProfile),
        ],
      ),
    );
  }
}

/// Remplace le contenu d'un onglet réservé aux joueurs connectés.
class LoginRequired extends StatelessWidget {
  const LoginRequired({required this.from, super.key});

  final String from;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.lock_outline, size: 48),
            const SizedBox(height: 12),
            Text(l.loginRequired, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () => context.push('/login?from=${Uri.encodeComponent(from)}'),
              child: Text(l.login),
            ),
            TextButton(onPressed: () => context.push('/register'), child: Text(l.createAccount)),
          ],
        ),
      ),
    );
  }
}

/// Garde des actions (acheter, déposer, candidater) : renvoie vers la connexion si besoin.
bool requireLogin(BuildContext context, bool loggedIn, String from) {
  if (loggedIn) return true;
  context.push('/login?from=${Uri.encodeComponent(from)}');
  return false;
}

/// Raccourci pour un écran plein avec bandeau démo.
class DemoScaffold extends StatelessWidget {
  const DemoScaffold({required this.title, required this.body, this.actions, super.key});

  final String title;
  final Widget body;
  final List<Widget>? actions;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(title), actions: actions),
      body: Column(
        children: [
          const DemoBanner(),
          Expanded(child: body),
        ],
      ),
    );
  }
}
