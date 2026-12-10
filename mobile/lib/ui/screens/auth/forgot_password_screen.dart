import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';
import 'phone_field.dart';

/// Réinitialisation du mot de passe par code SMS.
class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  ConsumerState<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _phone = TextEditingController();
  final _code = TextEditingController();
  final _password = TextEditingController();
  bool _codeSent = false;
  bool _busy = false;

  @override
  void dispose() {
    _phone.dispose();
    _code.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      await action();
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final auth = ref.read(authRepositoryProvider);
    return DemoScaffold(
      title: l.forgotPassword,
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(_codeSent ? l.resetCodeSent : l.resetIntro),
            const SizedBox(height: 16),
            PhoneField(controller: _phone),
            if (_codeSent) ...[
              const SizedBox(height: 12),
              TextFormField(
                controller: _code,
                keyboardType: TextInputType.number,
                inputFormatters: [
                  FilteringTextInputFormatter.digitsOnly,
                  LengthLimitingTextInputFormatter(6),
                ],
                decoration: InputDecoration(labelText: l.otpCode),
                validator: (v) => (v ?? '').length == 6 ? null : l.fieldRequired,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _password,
                obscureText: true,
                decoration: InputDecoration(labelText: l.newPassword, helperText: l.passwordHelp),
                validator: (v) => (v == null || v.length < 8) ? l.passwordTooShort : null,
              ),
            ],
            const SizedBox(height: 20),
            if (!_codeSent)
              BusyButton(
                label: l.sendCode,
                busy: _busy,
                onPressed: () => _run(() async {
                  await auth.requestPasswordReset(normalizePhone(_phone.text));
                  if (mounted) setState(() => _codeSent = true);
                }),
              )
            else
              BusyButton(
                label: l.resetPassword,
                busy: _busy,
                onPressed: () => _run(() async {
                  await auth.confirmPasswordReset(
                    normalizePhone(_phone.text),
                    _code.text,
                    _password.text,
                  );
                  if (!mounted) return;
                  this.context.showMessage(l.passwordChanged);
                  this.context.pushReplacement('/login');
                }),
              ),
          ],
        ),
      ),
    );
  }
}
