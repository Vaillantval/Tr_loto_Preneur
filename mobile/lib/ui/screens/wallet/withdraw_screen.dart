import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_client.dart';
import '../../../core/money.dart';
import '../../../data/models/commerce.dart';
import '../../../state/data_providers.dart';
import '../../../state/providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../auth/phone_field.dart';
import '../shell.dart';

/// Retrait MonCash / NatCash : devis des frais, confirmation, puis suivi dans la file.
class WithdrawScreen extends ConsumerStatefulWidget {
  const WithdrawScreen({super.key});

  @override
  ConsumerState<WithdrawScreen> createState() => _WithdrawScreenState();
}

class _WithdrawScreenState extends ConsumerState<WithdrawScreen> {
  final _form = GlobalKey<FormState>();
  final _amount = TextEditingController();
  final _recipient = TextEditingController();
  String _method = 'moncash';
  WithdrawalQuote? _quote;
  Withdrawal? _result;
  bool _busy = false;
  String _key = ApiClient.newIdempotencyKey();

  @override
  void initState() {
    super.initState();
    final phone = ref.read(sessionProvider).value?.phoneNumber ?? '';
    _recipient.text = phone.startsWith('509') ? phone.substring(3) : phone;
  }

  @override
  void dispose() {
    _amount.dispose();
    _recipient.dispose();
    super.dispose();
  }

  void _reset() => setState(() {
    _quote = null;
    _key = ApiClient.newIdempotencyKey();
  });

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _getQuote() async {
    if (!_form.currentState!.validate()) return;
    await _run(() async {
      final quote = await ref
          .read(walletRepositoryProvider)
          .quote(Money.tryParseInput(_amount.text)!, _method);
      if (mounted) setState(() => _quote = quote);
    });
  }

  Future<void> _confirm() async {
    final quote = _quote!;
    await _run(() async {
      final withdrawal = await ref
          .read(walletRepositoryProvider)
          .withdraw(
            amount: quote.amount,
            method: _method,
            recipient: normalizePhone(_recipient.text),
            idempotencyKey: _key,
          );
      ref
        ..invalidate(walletProvider)
        ..invalidate(withdrawalsProvider);
      if (mounted) setState(() => _result = withdrawal);
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    final config = ref.watch(configProvider).value;
    final wallet = ref.watch(walletProvider).value;
    final result = _result;
    if (result != null) {
      return DemoScaffold(
        title: l.withdraw,
        body: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Expanded(
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.schedule_send,
                        size: 64,
                        color: Theme.of(context).colorScheme.primary,
                      ),
                      const SizedBox(height: 16),
                      Text(
                        l.withdrawQueued(context.money(result.amount), result.recipient),
                        textAlign: TextAlign.center,
                      ),
                      if (result.queuePosition != null) ...[
                        const SizedBox(height: 8),
                        Text(l.queuePosition(result.queuePosition!)),
                      ],
                      const SizedBox(height: 8),
                      Text(l.withdrawQueueNote, textAlign: TextAlign.center),
                    ],
                  ),
                ),
              ),
              FilledButton(
                onPressed: () => context.pushReplacement('/wallet/history?tab=withdrawals'),
                child: Text(l.myWithdrawals),
              ),
            ],
          ),
        ),
      );
    }

    final min = config?.withdrawalMin ?? Money.zero;
    final max = config?.withdrawalMax ?? Money.zero;
    return DemoScaffold(
      title: l.withdraw,
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (wallet != null) InfoRow(l.walletWithdrawable, context.money(wallet.withdrawable)),
            const SizedBox(height: 12),
            TextFormField(
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(
                labelText: l.amountHtg,
                suffixText: 'HTG',
                helperText: max.isZero
                    ? null
                    : l.withdrawLimits(context.money(min), context.money(max)),
              ),
              onChanged: (_) => _reset(),
              validator: (v) {
                final amount = Money.tryParseInput(v ?? '');
                if (amount == null || amount.isZero) return l.amountInvalid;
                if (!max.isZero && (amount < min || amount > max)) {
                  return l.withdrawLimits(context.money(min), context.money(max));
                }
                if (wallet != null && amount > wallet.withdrawable) return l.insufficientBalance;
                return null;
              },
            ),
            const SizedBox(height: 16),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'moncash', label: Text('MonCash')),
                ButtonSegment(value: 'natcash', label: Text('NatCash')),
              ],
              selected: {_method},
              onSelectionChanged: (v) {
                _method = v.first;
                _reset();
              },
            ),
            const SizedBox(height: 16),
            PhoneField(controller: _recipient, label: l.recipientNumber),
            const SizedBox(height: 20),
            if (_quote == null)
              BusyButton(label: l.seeFees, busy: _busy, onPressed: _getQuote)
            else ...[
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    children: [
                      InfoRow(l.amount, context.money(_quote!.amount)),
                      InfoRow(l.fees, context.money(_quote!.fee)),
                      const Divider(),
                      InfoRow(l.totalDebited, context.money(_quote!.total)),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              BusyButton(label: l.confirmWithdrawal, busy: _busy, onPressed: _confirm),
              TextButton(onPressed: _reset, child: Text(l.edit)),
            ],
          ],
        ),
      ),
    );
  }
}
