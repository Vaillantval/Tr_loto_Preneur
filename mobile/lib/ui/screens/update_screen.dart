import 'dart:io';

import 'package:dio/dio.dart';
import 'package:material_ui/material_ui.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../format.dart';

/// Mise à jour obligatoire : la version installée est sous la version minimale.
class ForceUpdateScreen extends StatefulWidget {
  const ForceUpdateScreen({required this.apkUrl, required this.version, super.key});

  final String? apkUrl;
  final String version;

  @override
  State<ForceUpdateScreen> createState() => _ForceUpdateScreenState();
}

class _ForceUpdateScreenState extends State<ForceUpdateScreen> {
  double? _progress;
  String? _error;

  Future<void> _install() async {
    final url = widget.apkUrl;
    if (url == null) return;
    if (!Platform.isAndroid) {
      await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
      return;
    }
    setState(() {
      _progress = 0;
      _error = null;
    });
    try {
      final dir = await getTemporaryDirectory();
      final path = '${dir.path}/lotopreneur-${widget.version}.apk';
      await Dio().download(
        url,
        path,
        onReceiveProgress: (received, total) {
          if (total > 0 && mounted) setState(() => _progress = received / total);
        },
      );
      final result = await OpenFilex.open(path, type: 'application/vnd.android.package-archive');
      if (result.type != ResultType.done && mounted) {
        setState(() => _error = result.message);
      }
    } catch (error) {
      if (mounted) setState(() => _error = context.l10n.errorNetwork);
    } finally {
      if (mounted) setState(() => _progress = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.system_update, size: 64),
              const SizedBox(height: 16),
              Text(l.updateTitle, style: Theme.of(context).textTheme.headlineSmall),
              const SizedBox(height: 8),
              Text(l.updateBody(widget.version), textAlign: TextAlign.center),
              const SizedBox(height: 24),
              if (_progress != null)
                LinearProgressIndicator(value: _progress)
              else if (widget.apkUrl != null)
                FilledButton.icon(
                  onPressed: _install,
                  icon: const Icon(Icons.download),
                  label: Text(l.updateDownload),
                )
              else
                Text(l.updateContact, textAlign: TextAlign.center),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Compare deux versions « 1.2.10 » ; négatif si a < b.
int compareVersions(String a, String b) {
  List<int> parts(String v) =>
      v.split('+').first.split('.').map((p) => int.tryParse(p) ?? 0).toList();
  final pa = parts(a);
  final pb = parts(b);
  for (var i = 0; i < 3; i++) {
    final x = i < pa.length ? pa[i] : 0;
    final y = i < pb.length ? pb[i] : 0;
    if (x != y) return x.compareTo(y);
  }
  return 0;
}
