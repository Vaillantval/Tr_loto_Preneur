import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/api/api_client.dart';
import '../data/models/commerce.dart';
import '../data/models/draw.dart';
import '../data/models/fund.dart';
import '../data/models/notification.dart';
import '../data/models/user.dart';
import 'providers.dart';

final drawsProvider = FutureProvider.autoDispose<List<Draw>>((ref) async {
  final page = await ref.watch(drawRepositoryProvider).draws();
  return page.results;
});

final drawProvider = FutureProvider.autoDispose.family<Draw, String>(
  (ref, id) => ref.watch(drawRepositoryProvider).draw(id),
);

final drawResultsProvider = FutureProvider.autoDispose.family<DrawResults, String>(
  (ref, id) => ref.watch(drawRepositoryProvider).results(id),
);

final drawProofProvider = FutureProvider.autoDispose.family<DrawProof, String>(
  (ref, id) => ref.watch(drawRepositoryProvider).proof(id),
);

final walletProvider = FutureProvider.autoDispose<WalletBalance>((ref) {
  ref.watch(sessionProvider);
  return ref.watch(walletRepositoryProvider).balance();
});

final ticketsProvider = FutureProvider.autoDispose<Paginated<Ticket>>(
  (ref) => ref.watch(drawRepositoryProvider).tickets(),
);

final prizesProvider = FutureProvider.autoDispose<Paginated<Prize>>(
  (ref) => ref.watch(drawRepositoryProvider).prizes(),
);

final transactionsProvider = FutureProvider.autoDispose<Paginated<WalletTransaction>>(
  (ref) => ref.watch(walletRepositoryProvider).transactions(),
);

final withdrawalsProvider = FutureProvider.autoDispose<Paginated<Withdrawal>>(
  (ref) => ref.watch(walletRepositoryProvider).withdrawals(),
);

final fundCallsProvider = FutureProvider.autoDispose<List<FundCall>>(
  (ref) => ref.watch(fundRepositoryProvider).calls(),
);

final fundCallProvider = FutureProvider.autoDispose.family<FundCall, String>(
  (ref, id) => ref.watch(fundRepositoryProvider).call(id),
);

final myApplicationsProvider = FutureProvider.autoDispose<List<FundApplication>>(
  (ref) => ref.watch(fundRepositoryProvider).applications(),
);

final applicationProvider = FutureProvider.autoDispose.family<FundApplication, String>(
  (ref, id) => ref.watch(fundRepositoryProvider).application(id),
);

final storiesProvider = FutureProvider.autoDispose<List<Story>>(
  (ref) => ref.watch(fundRepositoryProvider).stories(),
);

final impactProvider = FutureProvider.autoDispose<ImpactSummary>(
  (ref) => ref.watch(contentRepositoryProvider).impact(),
);

final pagesProvider = FutureProvider.autoDispose<List<PageSummary>>(
  (ref) => ref.watch(contentRepositoryProvider).pages(),
);

final pageProvider = FutureProvider.autoDispose.family<PageContent, String>(
  (ref, slug) => ref.watch(contentRepositoryProvider).page(slug),
);

final kycProvider = FutureProvider.autoDispose<KycStatus>(
  (ref) => ref.watch(profileRepositoryProvider).kyc(),
);

/// Nombre de notifications non lues (pastille de la cloche).
final unreadCountProvider = FutureProvider.autoDispose<int>((ref) async {
  if (!ref.watch(isLoggedInProvider)) return 0;
  return (await ref.watch(notificationRepositoryProvider).list()).unread;
});

final notificationPreferencesProvider = FutureProvider.autoDispose<NotificationPreferences>(
  (ref) => ref.watch(notificationRepositoryProvider).preferences(),
);
