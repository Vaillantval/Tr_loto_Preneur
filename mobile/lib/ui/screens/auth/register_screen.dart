import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../data/models/user.dart';
import '../../../data/repositories/auth_repository.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';
import 'phone_field.dart';

const minimumAge = 18;

/// Âge révolu à une date donnée.
int ageOn(DateTime birth, DateTime today) {
  var age = today.year - birth.year;
  if (today.month < birth.month || (today.month == birth.month && today.day < birth.day)) {
    age--;
  }
  return age;
}

String isoDate(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-'
    '${d.day.toString().padLeft(2, '0')}';

class RegisterScreen extends ConsumerStatefulWidget {
  const RegisterScreen({super.key});

  @override
  ConsumerState<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends ConsumerState<RegisterScreen> {
  final _form = GlobalKey<FormState>();
  final _first = TextEditingController();
  final _last = TextEditingController();
  final _phone = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  DateTime? _birth;
  String? _department;
  bool _terms = false;
  bool _busy = false;
  Map<String, String> _serverErrors = const {};

  @override
  void dispose() {
    for (final c in [_first, _last, _phone, _email, _password]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _pickBirth() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _birth ?? DateTime(now.year - 25, now.month, now.day),
      firstDate: DateTime(now.year - 100),
      lastDate: now,
      initialEntryMode: DatePickerEntryMode.input,
    );
    if (picked != null) setState(() => _birth = picked);
  }

  Future<void> _submit() async {
    setState(() => _serverErrors = const {});
    if (!_form.currentState!.validate()) return;
    final l = context.l10n;
    if (_birth == null || ageOn(_birth!, DateTime.now()) < minimumAge) {
      context.showMessage(l.ageMinimum(minimumAge), error: true);
      return;
    }
    if (!_terms) {
      context.showMessage(l.termsRequired, error: true);
      return;
    }
    setState(() => _busy = true);
    final phone = normalizePhone(_phone.text);
    try {
      final result = await ref
          .read(sessionProvider.notifier)
          .register(
            RegistrationData(
              phoneNumber: phone,
              password: _password.text,
              firstName: _first.text.trim(),
              lastName: _last.text.trim(),
              dateOfBirth: isoDate(_birth!),
              department: _department!,
              language: ref.read(languageProvider),
              acceptTerms: true,
              email: _email.text.trim(),
            ),
          );
      if (!mounted) return;
      if (result.otpRequired) {
        context.go('/otp?phone=$phone');
      } else {
        context.go('/');
      }
    } catch (error) {
      if (!mounted) return;
      context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final departments = ref.watch(departmentsProvider);
    final pages = ref.watch(pagesProvider).value ?? const <PageSummary>[];
    String? slugOf(String kind) => pages.where((p) => p.kind == kind).firstOrNull?.slug;
    String? required(String? v) => (v == null || v.trim().isEmpty) ? l.fieldRequired : null;

    return DemoScaffold(
      title: l.createAccount,
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            TextFormField(
              controller: _first,
              textCapitalization: TextCapitalization.words,
              decoration: InputDecoration(labelText: l.firstName),
              validator: required,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _last,
              textCapitalization: TextCapitalization.words,
              decoration: InputDecoration(labelText: l.lastName),
              validator: required,
            ),
            const SizedBox(height: 12),
            PhoneField(controller: _phone),
            const SizedBox(height: 12),
            InkWell(
              onTap: _pickBirth,
              child: InputDecorator(
                decoration: InputDecoration(
                  labelText: l.birthDate,
                  suffixIcon: const Icon(Icons.calendar_today),
                ),
                child: Text(_birth == null ? '' : context.date(_birth!)),
              ),
            ),
            const SizedBox(height: 12),
            departments.when(
              data: (list) => DropdownButtonFormField<String>(
                initialValue: _department,
                isExpanded: true,
                decoration: InputDecoration(labelText: l.department, helperText: l.departmentHelp),
                items: [for (final d in list) DropdownMenuItem(value: d.code, child: Text(d.name))],
                onChanged: (v) => setState(() => _department = v),
                validator: (v) => v == null ? l.fieldRequired : null,
              ),
              loading: () => const LinearProgressIndicator(),
              error: (e, _) =>
                  ErrorView(error: e, onRetry: () => ref.invalidate(departmentsProvider)),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _password,
              obscureText: true,
              autofillHints: const [AutofillHints.newPassword],
              decoration: InputDecoration(
                labelText: l.password,
                helperText: l.passwordHelp,
                errorText: _serverErrors['password'],
              ),
              validator: (v) => (v == null || v.length < 8) ? l.passwordTooShort : null,
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _email,
              keyboardType: TextInputType.emailAddress,
              decoration: InputDecoration(labelText: l.emailOptional),
            ),
            const SizedBox(height: 12),
            CheckboxListTile(
              value: _terms,
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              onChanged: (v) => setState(() => _terms = v ?? false),
              title: Text(l.acceptTerms),
            ),
            Wrap(
              spacing: 8,
              children: [
                if (slugOf('terms') case final slug?)
                  TextButton(onPressed: () => context.push('/pages/$slug'), child: Text(l.terms)),
                if (slugOf('rules') case final slug?)
                  TextButton(onPressed: () => context.push('/pages/$slug'), child: Text(l.rules)),
              ],
            ),
            const SizedBox(height: 12),
            BusyButton(label: l.createAccount, busy: _busy, onPressed: _submit),
            TextButton(
              onPressed: () => context.pushReplacement('/login'),
              child: Text(l.haveAccount),
            ),
          ],
        ),
      ),
    );
  }
}
