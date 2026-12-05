import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'screens/auth/forgot_password_screen.dart';
import 'screens/auth/login_screen.dart';
import 'screens/auth/otp_screen.dart';
import 'screens/auth/register_screen.dart';
import 'screens/draws/draw_detail_screen.dart';
import 'screens/draws/draw_proof_screen.dart';
import 'screens/draws/draw_results_screen.dart';
import 'screens/fund/application_detail_screen.dart';
import 'screens/fund/application_form_screen.dart';
import 'screens/fund/call_detail_screen.dart';
import 'screens/fund/fund_screen.dart';
import 'screens/fund/impact_screen.dart';
import 'screens/fund/story_screen.dart';
import 'screens/home_screen.dart';
import 'screens/notifications/notifications_screen.dart';
import 'screens/payment/deposit_status_screen.dart';
import 'screens/payment/payment_webview_screen.dart';
import 'screens/profile/page_screen.dart';
import 'screens/profile/profile_screen.dart';
import 'screens/shell.dart';
import 'screens/tickets/tickets_screen.dart';
import 'screens/wallet/deposit_screen.dart';
import 'screens/wallet/history_screen.dart';
import 'screens/wallet/wallet_screen.dart';
import 'screens/wallet/withdraw_screen.dart';
import '../data/models/fund.dart';
import '../state/providers.dart';

final _rootKey = GlobalKey<NavigatorState>();

/// Écrans réservés aux visiteurs (inutiles une fois connecté).
const _guestOnly = {'/login', '/register', '/forgot-password'};

class _SessionListenable extends ChangeNotifier {
  void notify() => notifyListeners();
}

/// Racines des onglets : on y va (`go`) au lieu d'empiler un second exemplaire.
const tabRoots = {'/', '/tickets', '/wallet', '/fund', '/profile'};

/// Ouvre une route reçue du serveur (notification, push) ; ignore ce qui n'est pas un chemin.
void openRoute(GoRouter router, String? route) {
  if (route == null || !route.startsWith('/')) return;
  if (tabRoots.contains(Uri.parse(route).path)) {
    router.go(route);
  } else {
    router.push(route);
  }
}

final routerProvider = Provider<GoRouter>((ref) {
  final refresh = _SessionListenable();
  ref
    ..listen(isLoggedInProvider, (_, _) => refresh.notify())
    ..onDispose(refresh.dispose);

  return GoRouter(
    navigatorKey: _rootKey,
    initialLocation: '/',
    refreshListenable: refresh,
    redirect: (context, state) {
      final loggedIn = ref.read(isLoggedInProvider);
      if (loggedIn && _guestOnly.contains(state.matchedLocation)) {
        return state.uri.queryParameters['from'] ?? '/';
      }
      return null;
    },
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => HomeShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [GoRoute(path: '/', builder: (_, _) => const HomeScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/tickets', builder: (_, _) => const TicketsScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/wallet', builder: (_, _) => const WalletScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/fund', builder: (_, _) => const FundScreen())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/profile', builder: (_, _) => const ProfileScreen())],
          ),
        ],
      ),
      GoRoute(
        path: '/login',
        parentNavigatorKey: _rootKey,
        builder: (_, state) => LoginScreen(from: state.uri.queryParameters['from']),
      ),
      GoRoute(path: '/register', builder: (_, _) => const RegisterScreen()),
      GoRoute(
        path: '/otp',
        builder: (_, state) => OtpScreen(phone: state.uri.queryParameters['phone'] ?? ''),
      ),
      GoRoute(path: '/forgot-password', builder: (_, _) => const ForgotPasswordScreen()),
      GoRoute(
        path: '/draws/:id',
        builder: (_, state) => DrawDetailScreen(id: state.pathParameters['id']!),
        routes: [
          GoRoute(
            path: 'results',
            builder: (_, state) => DrawResultsScreen(id: state.pathParameters['id']!),
          ),
          GoRoute(
            path: 'proof',
            builder: (_, state) => DrawProofScreen(id: state.pathParameters['id']!),
          ),
        ],
      ),
      GoRoute(
        path: '/payment',
        builder: (_, state) => PaymentWebViewScreen(args: state.extra! as PaymentArgs),
      ),
      GoRoute(
        path: '/deposits/:id',
        builder: (_, state) => DepositStatusScreen(
          depositId: state.pathParameters['id']!,
          orderId: state.uri.queryParameters['order'],
        ),
      ),
      GoRoute(path: '/wallet/deposit', builder: (_, _) => const DepositScreen()),
      GoRoute(path: '/wallet/withdraw', builder: (_, _) => const WithdrawScreen()),
      GoRoute(
        path: '/wallet/history',
        builder: (_, state) =>
            HistoryScreen(initialTab: state.uri.queryParameters['tab'] == 'withdrawals' ? 1 : 0),
      ),
      GoRoute(
        path: '/fund/calls/:id',
        builder: (_, state) => CallDetailScreen(id: state.pathParameters['id']!),
      ),
      GoRoute(
        path: '/fund/apply/:callId',
        builder: (_, state) => ApplicationFormScreen(
          callId: state.pathParameters['callId']!,
          existing: state.extra as FundApplication?,
        ),
      ),
      GoRoute(
        path: '/fund/applications/:id',
        builder: (_, state) => ApplicationDetailScreen(id: state.pathParameters['id']!),
      ),
      GoRoute(
        path: '/fund/stories/:id',
        builder: (_, state) => StoryScreen(story: state.extra! as Story),
      ),
      GoRoute(path: '/impact', builder: (_, _) => const ImpactScreen()),
      GoRoute(path: '/notifications', builder: (_, _) => const NotificationsScreen()),
      GoRoute(
        path: '/pages/:slug',
        builder: (_, state) => PageScreen(slug: state.pathParameters['slug']!),
      ),
    ],
  );
});
