import '../../core/money.dart';
import 'json.dart';

abstract final class DrawStatus {
  static const draft = 'draft';
  static const scheduled = 'scheduled';
  static const open = 'open';
  static const closed = 'closed';
  static const decisionRequired = 'decision_required';
  static const drawing = 'drawing';
  static const pendingValidation = 'pending_validation';
  static const published = 'published';
  static const cancelled = 'cancelled';
}

class Pool {
  const Pool({
    required this.key,
    required this.department,
    required this.departmentName,
    required this.status,
    required this.statusLabel,
    required this.winnersCount,
    required this.ticketsSold,
    this.prizeAmount,
    this.prizeTotal,
  });

  factory Pool.fromJson(Json json) => Pool(
    key: str(json['key']),
    department: json['department'] as String?,
    departmentName: str(json['department_name']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    winnersCount: (json['winners_count'] as num?)?.toInt() ?? 0,
    ticketsSold: (json['tickets_sold'] as num?)?.toInt() ?? 0,
    prizeAmount: moneyOrNull(json['prize_amount']),
    prizeTotal: moneyOrNull(json['prize_total']),
  );

  final String key;
  final String? department;
  final String departmentName;
  final String status;
  final String statusLabel;
  final int winnersCount;
  final int ticketsSold;
  final Money? prizeAmount;
  final Money? prizeTotal;

  String get label => departmentName.isEmpty ? key : departmentName;
}

class Draw {
  const Draw({
    required this.id,
    required this.name,
    required this.status,
    required this.statusLabel,
    required this.geoMode,
    required this.geoModeLabel,
    required this.drawMode,
    required this.drawModeLabel,
    required this.ticketPrice,
    required this.prizeType,
    required this.winnersCount,
    required this.salesOpenAt,
    required this.salesCloseAt,
    required this.drawAt,
    this.prizeAmount,
    this.prizePercent,
    this.publishedAt,
    this.departmentChoice = 'residence',
    this.maxTicketsPerPlayer = 0,
    this.location = '',
    this.broadcastUrl = '',
    this.witnesses = '',
    this.configHash = '',
    this.seedCommitment = '',
    this.drandRound,
    this.pools = const [],
  });

  factory Draw.fromJson(Json json) => Draw(
    id: str(json['id']),
    name: str(json['name']),
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    geoMode: str(json['geo_mode']),
    geoModeLabel: str(json['geo_mode_label']),
    drawMode: str(json['draw_mode']),
    drawModeLabel: str(json['draw_mode_label']),
    ticketPrice: money(json['ticket_price']),
    prizeType: str(json['prize_type']),
    prizeAmount: moneyOrNull(json['prize_amount']),
    prizePercent: json['prize_percent'] as String?,
    winnersCount: (json['winners_count'] as num?)?.toInt() ?? 1,
    salesOpenAt: requireDate(json['sales_open_at']),
    salesCloseAt: requireDate(json['sales_close_at']),
    drawAt: requireDate(json['draw_at']),
    publishedAt: parseDate(json['published_at']),
    departmentChoice: (json['department_choice'] as String?) ?? 'residence',
    maxTicketsPerPlayer: (json['max_tickets_per_player'] as num?)?.toInt() ?? 0,
    location: str(json['location']),
    broadcastUrl: str(json['broadcast_url']),
    witnesses: str(json['witnesses']),
    configHash: str(json['config_hash']),
    seedCommitment: str(json['seed_commitment']),
    drandRound: (json['drand_round'] as num?)?.toInt(),
    pools: jsonList(json['pools']).map(Pool.fromJson).toList(),
  );

  final String id;
  final String name;
  final String status;
  final String statusLabel;
  final String geoMode;
  final String geoModeLabel;
  final String drawMode;
  final String drawModeLabel;
  final Money ticketPrice;
  final String prizeType;
  final Money? prizeAmount;
  final String? prizePercent;
  final int winnersCount;
  final DateTime salesOpenAt;
  final DateTime salesCloseAt;
  final DateTime drawAt;
  final DateTime? publishedAt;
  final String departmentChoice;
  final int maxTicketsPerPlayer;
  final String location;
  final String broadcastUrl;
  final String witnesses;
  final String configHash;
  final String seedCommitment;
  final int? drandRound;
  final List<Pool> pools;

  bool get isOnSale => status == DrawStatus.open && DateTime.now().isBefore(salesCloseAt);
  bool get isPublished => status == DrawStatus.published;
  bool get isCancelled => status == DrawStatus.cancelled;
  bool get isPhysical => drawMode == 'physical';
  bool get isDepartmental => geoMode == 'departmental';
  bool get freeDepartmentChoice => isDepartmental && departmentChoice == 'free';
}

class Winner {
  const Winner({
    required this.pool,
    required this.rank,
    required this.orderNumber,
    required this.ticket,
    required this.player,
    required this.amount,
  });

  factory Winner.fromJson(Json json) => Winner(
    pool: str(json['pool']),
    rank: (json['rank'] as num?)?.toInt() ?? 1,
    orderNumber: (json['order_number'] as num?)?.toInt(),
    ticket: str(json['ticket']),
    player: str(json['player']),
    amount: money(json['amount']),
  );

  final String pool;
  final int rank;
  final int? orderNumber;
  final String ticket;
  final String player;
  final Money amount;
}

class DrawResults {
  const DrawResults({required this.winners, required this.pools, this.publishedAt});

  factory DrawResults.fromJson(Json json) => DrawResults(
    publishedAt: parseDate(json['published_at']),
    winners: jsonList(json['winners']).map(Winner.fromJson).toList(),
    pools: jsonList(json['pools']).map(Pool.fromJson).toList(),
  );

  final DateTime? publishedAt;
  final List<Winner> winners;
  final List<Pool> pools;
}

/// Éléments de preuve d'un tirage : de quoi refaire le calcul avec `verify_draw.py`.
class DrawProof {
  const DrawProof(this.raw);

  final Json raw;

  String get configHash => str(raw['config_hash']);
  String get seedCommitment => str(raw['seed_commitment']);
  String get seedSecret => str(raw['seed_secret']);
  String get listsHash => str(raw['lists_hash']);
  String get finalSeed => str(raw['final_seed']);
  Json get drand => (raw['drand'] as Json?) ?? const {};
  List<Json> get pools => jsonList(raw['pools']);
  bool get isPhysical => raw['draw_mode'] == 'physical';
  String get location => str(raw['location']);
  String get witnesses => str(raw['witnesses']);
  String get method => str(raw['method']);
  String? get minutesUrl => raw['pv'] as String?;
  String? get videoUrl => (raw['video_url'] ?? raw['video']) as String?;
  String? get broadcastUrl => raw['broadcast_url'] as String?;
}
