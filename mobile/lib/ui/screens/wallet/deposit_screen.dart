import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_client.dart';
import '../../../core/money.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../payment/payment_webview_screen.dart';
import '../shell.dart';

/// Dépôt minimum imposé par PlopPlop.
const minimumDeposit = Money(2000);

class DepositScreen extends ConsumerStatefulWidget {
  const DepositScreen({super.key});

  @override
  ConsumerState<DepositScreen> createState() => _DepositScreenState();
}

class _DepositScreenState extends ConsumerState<DepositScreen> {
  final _form = GlobalKey<FormState>();
  final _amount = TextEditingController();
  String? _method;
  bool _busy = false;
  String _key = ApiClient.newIdempotencyKey();

  @override
  void dispose() {
    _amount.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      final deposit = await ref
          .read(walletRepositoryProvider)
          .deposit(
            amount: Money.tryParseInput(_amount.text)!,
            method: _method!,
            idempotencyKey: _key,
          );
      _key = ApiClient.newIdempotencyKey();
      if (!mounted) return;
      if (deposit.paymentUrl == null) {
        context.pushReplacement('/deposits/${deposit.id}');
      } else {
        context.pushReplacement(
          '/payment',
          extra: PaymentArgs(depositId: deposit.id, url: deposit.paymentUrl!),
        );
      }
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final methods = ref.watch(configProvider).value?.paymentMethods ?? const <String>[];
    return DemoScaffold(
      title: l.deposit,
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            TextFormField(
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: l.amountHtg, suffixText: 'HTG'),
              onChanged: (_) => _key = ApiClient.newIdempotencyKey(),
              validator: (v) {
                final amount = Money.tryParseInput(v ?? '');
                if (amount == null) return l.amountInvalid;
                if (amount < minimumDeposit) return l.depositMinimum(context.money(minimumDeposit));
                return null;
              },
            ),
            const SizedBox(height: 16),
            Text(l.paymentMethod, style: Theme.of(context).textTheme.titleSmall),
            RadioGroup<String>(
              groupValue: _method,
              onChanged: (v) => setState(() {
                _method = v;
                _key = ApiClient.newIdempotencyKey();
              }),
              child: Column(
                children: [
                  for (final m in methods)
                    RadioListTile<String>(value: m, title: Text(methodLabel(m))),
                ],
              ),
            ),
            if (methods.contains('carte'))
              Text(l.cardUsdNote, style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: 16),
            BusyButton(
              label: l.continueToPayment,
              busy: _busy,
              onPressed: _method == null ? null : _submit,
            ),
          ],
        ),
      ),
    );
  }
}
