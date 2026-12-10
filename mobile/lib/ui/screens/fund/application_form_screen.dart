import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/money.dart';
import '../../../data/models/fund.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';
import 'labels.dart';

/// Brouillon de candidature : création puis modifications tant qu'il n'est pas soumis.
class ApplicationFormScreen extends ConsumerStatefulWidget {
  const ApplicationFormScreen({required this.callId, this.existing, super.key});

  final String callId;
  final FundApplication? existing;

  @override
  ConsumerState<ApplicationFormScreen> createState() => _ApplicationFormScreenState();
}

class _ApplicationFormScreenState extends ConsumerState<ApplicationFormScreen> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.existing?.projectName);
  late final _description = TextEditingController(text: widget.existing?.description);
  late final _budget = TextEditingController(text: _amountText(widget.existing?.budgetTotal));
  late final _amount = TextEditingController(text: _amountText(widget.existing?.amountRequested));
  late final _use = TextEditingController(text: widget.existing?.useOfFunds);
  late final _jobs = TextEditingController(text: '${widget.existing?.jobsExpected ?? ''}');
  late String? _sector = widget.existing?.sector;
  late String? _department = widget.existing?.department;
  bool _busy = false;

  static String _amountText(Money? m) => m == null || m.isZero ? '' : m.toApi();

  @override
  void dispose() {
    for (final c in [_name, _description, _budget, _amount, _use, _jobs]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final fields = <String, dynamic>{
      'project_name': _name.text.trim(),
      'sector': _sector,
      'department': ?_department,
      'description': _description.text.trim(),
      'budget_total': (Money.tryParseInput(_budget.text) ?? Money.zero).toApi(),
      'amount_requested': (Money.tryParseInput(_amount.text) ?? Money.zero).toApi(),
      'use_of_funds': _use.text.trim(),
      'jobs_expected': int.tryParse(_jobs.text) ?? 0,
    };
    try {
      final repo = ref.read(fundRepositoryProvider);
      final saved = widget.existing == null
          ? await repo.create({'call': widget.callId, ...fields})
          : await repo.update(widget.existing!.id, fields);
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(applicationProvider(saved.id));
      if (!mounted) return;
      context.showMessage(context.l10n.draftSaved);
      context.pushReplacement('/fund/applications/${saved.id}');
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final departments = ref.watch(departmentsProvider).value ?? const [];
    final call = ref.watch(fundCallProvider(widget.callId)).value;
    final user = ref.watch(sessionProvider).value;
    _department ??= user?.department;
    final allowedSectors = call == null || call.sectors.isEmpty ? sectors : call.sectors;
    String? required(String? v) => (v == null || v.trim().isEmpty) ? l.fieldRequired : null;
    String? amount(String? v) => Money.tryParseInput(v ?? '') == null ? l.amountInvalid : null;

    return DemoScaffold(
      title: widget.existing == null ? l.newApplication : l.editApplication,
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (call != null) Text(call.title, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 12),
            TextFormField(
              controller: _name,
              decoration: InputDecoration(labelText: l.projectName),
              validator: required,
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: allowedSectors.contains(_sector) ? _sector : null,
              isExpanded: true,
              decoration: InputDecoration(labelText: l.sector),
              items: [
                for (final s in allowedSectors)
                  DropdownMenuItem(value: s, child: Text(sectorLabel(context, s))),
              ],
              onChanged: (v) => setState(() => _sector = v),
              validator: (v) => v == null ? l.fieldRequired : null,
            ),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: _department,
              isExpanded: true,
              decoration: InputDecoration(labelText: l.projectDepartment),
              items: [
                for (final d in departments) DropdownMenuItem(value: d.code, child: Text(d.name)),
              ],
              onChanged: (v) => setState(() => _department = v),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _description,
              minLines: 4,
              maxLines: 10,
              decoration: InputDecoration(
                labelText: l.projectDescription,
                helperText: l.projectDescriptionHelp,
                alignLabelWithHint: true,
              ),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _budget,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: l.budgetTotal, suffixText: 'HTG'),
              validator: amount,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(
                labelText: l.amountRequested,
                suffixText: 'HTG',
                helperText: call == null
                    ? null
                    : l.capPerProject(context.money(call.maxAmountPerProject)),
              ),
              validator: amount,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _use,
              minLines: 2,
              maxLines: 6,
              decoration: InputDecoration(labelText: l.useOfFunds, alignLabelWithHint: true),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _jobs,
              keyboardType: TextInputType.number,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              decoration: InputDecoration(labelText: l.jobsExpected),
            ),
            const SizedBox(height: 20),
            BusyButton(label: l.saveDraft, busy: _busy, onPressed: _save),
          ],
        ),
      ),
    );
  }
}
