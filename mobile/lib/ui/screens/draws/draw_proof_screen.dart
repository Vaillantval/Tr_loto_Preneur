import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../state/data_providers.dart';
import '../../format.dart';
import '../../widgets/common.dart';
import '../shell.dart';

/// Éléments de vérification : n'importe qui peut refaire le calcul (`verify_draw.py`).
class DrawProofScreen extends ConsumerWidget {
  const DrawProofScreen({required this.id, super.key});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = context.l10n;
    final proof = ref.watch(drawProofProvider(id));
    return DemoScaffold(
      title: l.proofTitle,
      body: AsyncView(
        value: proof,
        onRetry: () => ref.invalidate(drawProofProvider(id)),
        builder: (proof) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(proof.isPhysical ? l.proofPhysicalIntro : l.proofOnlineIntro),
            const SizedBox(height: 12),
            _HashTile(label: l.configHash, value: proof.configHash),
            if (!proof.isPhysical) ...[
              _HashTile(label: l.seedCommitment, value: proof.seedCommitment),
              _HashTile(label: l.seedSecret, value: proof.seedSecret),
              _HashTile(label: l.listsHash, value: proof.listsHash),
              _HashTile(label: l.drandRound, value: '${proof.drand['round'] ?? ''}'),
              _HashTile(label: l.drandRandomness, value: '${proof.drand['randomness'] ?? ''}'),
              _HashTile(label: l.finalSeed, value: proof.finalSeed),
            ] else ...[
              if (proof.location.isNotEmpty) InfoRow(l.location, proof.location),
              if (proof.witnesses.isNotEmpty) InfoRow(l.witnesses, proof.witnesses),
              if (proof.method.isNotEmpty) InfoRow(l.drawMethod, proof.method),
              for (final (label, url) in [(l.minutes, proof.minutesUrl), (l.video, proof.videoUrl)])
                if (url != null)
                  TextButton.icon(
                    onPressed: () =>
                        launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication),
                    icon: const Icon(Icons.open_in_new),
                    label: Text(label),
                  ),
            ],
            SectionTitle(l.poolLists),
            for (final pool in proof.pools)
              _HashTile(label: '${pool['key']} — SHA-256', value: '${pool['sha256'] ?? ''}'),
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: () {
                Clipboard.setData(
                  ClipboardData(text: const JsonEncoder.withIndent('  ').convert(proof.raw)),
                );
                context.showMessage(l.copied);
              },
              icon: const Icon(Icons.copy_all),
              label: Text(l.copyProof),
            ),
          ],
        ),
      ),
    );
  }
}

class _HashTile extends StatelessWidget {
  const _HashTile({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(label),
      subtitle: SelectableText(
        value.isEmpty ? '—' : value,
        style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
      ),
      trailing: value.isEmpty
          ? null
          : IconButton(
              tooltip: context.l10n.copy,
              icon: const Icon(Icons.copy),
              onPressed: () {
                Clipboard.setData(ClipboardData(text: value));
                context.showMessage(context.l10n.copied);
              },
            ),
    );
  }
}
