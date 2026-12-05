import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/money.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';
import 'labels.dart';

const maxUploadBytes = 10 * 1024 * 1024;

Future<MultipartFile?> pickFile(BuildContext context, {bool imagesOnly = false}) async {
  final files = await FilePicker.pickFiles(
    type: imagesOnly ? FileType.image : FileType.custom,
    allowedExtensions: imagesOnly ? null : ['pdf', 'jpg', 'jpeg', 'png'],
  );
  if (files.isEmpty) return null;
  final file = files.first;
  final size = await file.length() ?? 0;
  if (size > maxUploadBytes) {
    if (context.mounted) context.showMessage(context.l10n.fileTooLarge, error: true);
    return null;
  }
  return MultipartFile.fromBytes(await file.readAsBytes(), filename: file.name);
}

class ApplicationDetailScreen extends ConsumerStatefulWidget {
  const ApplicationDetailScreen({required this.id, super.key});

  final String id;

  @override
  ConsumerState<ApplicationDetailScreen> createState() => _ApplicationDetailScreenState();
}

class _ApplicationDetailScreenState extends ConsumerState<ApplicationDetailScreen> {
  bool _busy = false;

  Future<void> _run(Future<void> Function() action, {String? success}) async {
    setState(() => _busy = true);
    try {
      await action();
      ref
        ..invalidate(applicationProvider(widget.id))
        ..invalidate(myApplicationsProvider);
      if (mounted && success != null) context.showMessage(success);
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _upload(String kind) async {
    final file = await pickFile(context, imagesOnly: kind == 'photo');
    if (file == null || !mounted) return;
    await _run(
      () => ref.read(fundRepositoryProvider).uploadDocument(widget.id, kind, file),
      success: context.l10n.documentUploaded,
    );
  }

  Future<void> _submit() async {
    final l = context.l10n;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l.submitApplication),
        content: Text(l.submitWarning),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(l.cancel)),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(l.submit)),
        ],
      ),
    );
    if (ok != true) return;
    await _run(() => ref.read(fundRepositoryProvider).submit(widget.id));
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final application = ref.watch(applicationProvider(widget.id));
    return DemoScaffold(
      title: l.myApplication,
      body: AsyncView(
        value: application,
        onRetry: () => ref.invalidate(applicationProvider(widget.id)),
        builder: (app) {
          final call = ref.watch(fundCallProvider(app.callId)).value;
          final required = call?.requiredDocuments ?? const <String>[];
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(app.projectName, style: Theme.of(context).textTheme.headlineSmall),
              const SizedBox(height: 4),
              StatusChip(label: app.statusLabel),
              const SizedBox(height: 12),
              InfoRow(l.sector, sectorLabel(context, app.sector)),
              InfoRow(l.amountRequested, context.money(app.amountRequested)),
              if (app.amountGranted != null)
                InfoRow(l.amountGranted, context.money(app.amountGranted!)),
              if (app.submittedAt != null)
                InfoRow(l.submittedOn, context.dateTime(app.submittedAt!)),
              if (app.eligibilityReport.isNotEmpty) ...[
                SectionTitle(l.eligibilityIssues),
                for (final f in app.eligibilityReport)
                  ListTile(
                    leading: Icon(Icons.error_outline, color: Theme.of(context).colorScheme.error),
                    title: Text(f.label),
                    subtitle: Text(f.message),
                  ),
              ],
              SectionTitle(l.documents),
              for (final kind in {...required, ...app.documents, if (app.isDraft) ...documentKinds})
                ListTile(
                  leading: Icon(
                    app.documents.contains(kind)
                        ? Icons.check_circle
                        : Icons.radio_button_unchecked,
                  ),
                  title: Text(documentLabel(context, kind)),
                  subtitle: required.contains(kind) ? Text(l.requiredDocument) : null,
                  trailing: app.isDraft
                      ? IconButton(
                          tooltip: l.addFile,
                          icon: const Icon(Icons.upload_file),
                          onPressed: _busy ? null : () => _upload(kind),
                        )
                      : null,
                ),
              if (app.isDraft) ...[
                const SizedBox(height: 16),
                OutlinedButton.icon(
                  onPressed: () => context.push('/fund/apply/${app.callId}', extra: app),
                  icon: const Icon(Icons.edit),
                  label: Text(l.editApplication),
                ),
                const SizedBox(height: 8),
                BusyButton(label: l.submitApplication, busy: _busy, onPressed: _submit),
              ],
              if (app.disbursements.isNotEmpty) ...[
                SectionTitle(l.disbursements),
                for (final d in app.disbursements)
                  ListTile(
                    leading: CircleAvatar(child: Text('${d.tranche}')),
                    title: Text(context.money(d.amount)),
                    subtitle: d.paidAt == null ? null : Text(context.date(d.paidAt!)),
                    trailing: StatusChip(label: d.statusLabel),
                  ),
              ],
              if (app.canReport) ...[
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: () => showModalBottomSheet<void>(
                    context: context,
                    isScrollControlled: true,
                    builder: (_) => ReportSheet(applicationId: app.id),
                  ),
                  icon: const Icon(Icons.assignment_outlined),
                  label: Text(l.sendReport),
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}

/// Rapport d'étape du bénéficiaire (texte, emplois, chiffre d'affaires, photos).
class ReportSheet extends ConsumerStatefulWidget {
  const ReportSheet({required this.applicationId, super.key});

  final String applicationId;

  @override
  ConsumerState<ReportSheet> createState() => _ReportSheetState();
}

class _ReportSheetState extends ConsumerState<ReportSheet> {
  final _form = GlobalKey<FormState>();
  final _text = TextEditingController();
  final _jobs = TextEditingController();
  final _revenue = TextEditingController();
  final _photos = <MultipartFile>[];
  bool _busy = false;

  @override
  void dispose() {
    _text.dispose();
    _jobs.dispose();
    _revenue.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      await ref
          .read(fundRepositoryProvider)
          .report(
            widget.applicationId,
            text: _text.text.trim(),
            jobsCreated: int.tryParse(_jobs.text),
            revenue: Money.tryParseInput(_revenue.text)?.toApi(),
            photos: _photos,
          );
      ref.invalidate(applicationProvider(widget.applicationId));
      if (!mounted) return;
      Navigator.pop(context);
      context.showMessage(context.l10n.reportSent);
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: Form(
        key: _form,
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.all(16),
          children: [
            Text(l.sendReport, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            TextFormField(
              controller: _text,
              minLines: 3,
              maxLines: 8,
              decoration: InputDecoration(labelText: l.reportText, alignLabelWithHint: true),
              validator: (v) => (v ?? '').trim().isEmpty ? l.fieldRequired : null,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _jobs,
              keyboardType: TextInputType.number,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              decoration: InputDecoration(labelText: l.jobsCreated),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _revenue,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: l.quarterRevenue, suffixText: 'HTG'),
              validator: (v) =>
                  (v ?? '').isEmpty || Money.tryParseInput(v!) != null ? null : l.amountInvalid,
            ),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _photos.length >= 5
                  ? null
                  : () async {
                      final file = await pickFile(context, imagesOnly: true);
                      if (file != null) setState(() => _photos.add(file));
                    },
              icon: const Icon(Icons.add_a_photo_outlined),
              label: Text(l.addPhotos(_photos.length)),
            ),
            const SizedBox(height: 16),
            BusyButton(label: l.send, busy: _busy, onPressed: _send),
          ],
        ),
      ),
    );
  }
}
