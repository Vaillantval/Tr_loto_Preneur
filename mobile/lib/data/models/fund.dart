import '../../core/money.dart';
import 'json.dart';

class Criterion {
  const Criterion(this.label, this.weight, this.maxPoints);

  final String label;
  final String weight;
  final int maxPoints;
}

class FundCall {
  const FundCall({
    required this.id,
    required this.title,
    required this.description,
    required this.departments,
    required this.opensAt,
    required this.closesAt,
    required this.isOpen,
    required this.envelope,
    required this.maxAmountPerProject,
    required this.sectors,
    required this.requiredDocuments,
    required this.criteria,
    required this.conditions,
  });

  factory FundCall.fromJson(Json json) => FundCall(
    id: str(json['id']),
    title: str(json['title']),
    description: str(json['description']),
    departments: strList(json['departments']),
    opensAt: requireDate(json['opens_at']),
    closesAt: requireDate(json['closes_at']),
    isOpen: json['is_open'] == true,
    envelope: money(json['envelope']),
    maxAmountPerProject: money(json['max_amount_per_project']),
    sectors: strList(json['sectors']),
    requiredDocuments: strList(json['required_documents']),
    criteria: jsonList(json['criteria'])
        .map(
          (c) => Criterion(
            str(c['label']),
            str(c['weight']),
            (c['max_points'] as num?)?.toInt() ?? 10,
          ),
        )
        .toList(),
    conditions: strList(json['conditions']),
  );

  final String id;
  final String title;
  final String description;
  final List<String> departments;
  final DateTime opensAt;
  final DateTime closesAt;
  final bool isOpen;
  final Money envelope;
  final Money maxAmountPerProject;
  final List<String> sectors;
  final List<String> requiredDocuments;
  final List<Criterion> criteria;
  final List<String> conditions;
}

class EligibilityFailure {
  const EligibilityFailure(this.rule, this.label, this.message);

  final String rule;
  final String label;
  final String message;
}

class Disbursement {
  const Disbursement({
    required this.tranche,
    required this.amount,
    required this.status,
    required this.statusLabel,
    this.paidAt,
  });

  final int tranche;
  final Money amount;
  final String status;
  final String statusLabel;
  final DateTime? paidAt;
}

abstract final class ApplicationStatus {
  static const draft = 'draft';
  static const funded = 'funded';
  static const followUp = 'follow_up';
}

class FundApplication {
  const FundApplication({
    required this.id,
    required this.callId,
    required this.department,
    required this.projectName,
    required this.sector,
    required this.description,
    required this.budgetTotal,
    required this.amountRequested,
    required this.useOfFunds,
    required this.jobsExpected,
    required this.status,
    required this.statusLabel,
    required this.eligibilityReport,
    required this.documents,
    required this.disbursements,
    this.amountGranted,
    this.submittedAt,
  });

  factory FundApplication.fromJson(Json json) => FundApplication(
    id: str(json['id']),
    callId: str(json['call']),
    department: json['department'] as String?,
    projectName: str(json['project_name']),
    sector: str(json['sector']),
    description: str(json['description']),
    budgetTotal: money(json['budget_total']),
    amountRequested: money(json['amount_requested']),
    useOfFunds: str(json['use_of_funds']),
    jobsExpected: (json['jobs_expected'] as num?)?.toInt() ?? 0,
    status: str(json['status']),
    statusLabel: str(json['status_label']),
    eligibilityReport: jsonList(
      json['eligibility_report'],
    ).map((f) => EligibilityFailure(str(f['rule']), str(f['label']), str(f['message']))).toList(),
    documents: jsonList(json['documents']).map((d) => str(d['kind'])).toList(),
    disbursements: jsonList(json['disbursements'])
        .map(
          (d) => Disbursement(
            tranche: (d['tranche'] as num).toInt(),
            amount: money(d['amount']),
            status: str(d['status']),
            statusLabel: str(d['status_label']),
            paidAt: parseDate(d['paid_at']),
          ),
        )
        .toList(),
    amountGranted: moneyOrNull(json['amount_granted']),
    submittedAt: parseDate(json['submitted_at']),
  );

  final String id;
  final String callId;
  final String? department;
  final String projectName;
  final String sector;
  final String description;
  final Money budgetTotal;
  final Money amountRequested;
  final String useOfFunds;
  final int jobsExpected;
  final String status;
  final String statusLabel;
  final List<EligibilityFailure> eligibilityReport;
  final List<String> documents;
  final List<Disbursement> disbursements;
  final Money? amountGranted;
  final DateTime? submittedAt;

  bool get isDraft => status == ApplicationStatus.draft;
  bool get canReport => status == ApplicationStatus.funded || status == ApplicationStatus.followUp;
}

class Story {
  const Story({
    required this.id,
    required this.title,
    required this.body,
    this.photo,
    this.department,
    this.publishedAt,
  });

  factory Story.fromJson(Json json) => Story(
    id: str(json['id']),
    title: str(json['title']),
    body: str(json['body']),
    photo: json['photo'] as String?,
    department: json['department'] as String?,
    publishedAt: parseDate(json['published_at']),
  );

  final String id;
  final String title;
  final String body;
  final String? photo;
  final String? department;
  final DateTime? publishedAt;
}

class ImpactSummary {
  const ImpactSummary(this.raw);

  final Json raw;

  int get ticketsSold => (raw['tickets_sold'] as num?)?.toInt() ?? 0;
  Money get fundCollected => money(raw['fund_collected']);
  int get projectsFunded => (raw['projects_funded'] as num?)?.toInt() ?? 0;
  Money get amountDisbursed => money(raw['amount_disbursed']);
  int get jobsDeclared => (raw['jobs_declared'] as num?)?.toInt() ?? 0;
  Money get prizesPaid => money(raw['prizes_paid']);
}
