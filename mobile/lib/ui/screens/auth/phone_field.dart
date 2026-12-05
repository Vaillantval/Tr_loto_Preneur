import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../format.dart';

/// Numéro haïtien au format attendu par l'API : 509XXXXXXXX.
String normalizePhone(String input) {
  final digits = input.replaceAll(RegExp(r'\D'), '');
  if (digits.length == 8) return '509$digits';
  return digits;
}

bool isValidPhone(String input) => RegExp(r'^509\d{8}$').hasMatch(normalizePhone(input));

class PhoneField extends StatelessWidget {
  const PhoneField({required this.controller, this.label, super.key});

  final TextEditingController controller;
  final String? label;

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return TextFormField(
      controller: controller,
      keyboardType: TextInputType.phone,
      autofillHints: const [AutofillHints.telephoneNumber],
      inputFormatters: [
        FilteringTextInputFormatter.allow(RegExp(r'[\d +]')),
        LengthLimitingTextInputFormatter(15),
      ],
      decoration: InputDecoration(
        labelText: label ?? l.phone,
        hintText: '3712 3456',
        prefixText: '+509 ',
        helperText: l.phoneHelp,
      ),
      validator: (value) => isValidPhone(value ?? '') ? null : l.phoneInvalid,
    );
  }
}
