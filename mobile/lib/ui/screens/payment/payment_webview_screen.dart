import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../../../core/env.dart';
import '../../format.dart';

class PaymentArgs {
  const PaymentArgs({required this.depositId, required this.url, this.orderId});

  final String depositId;
  final String url;
  final String? orderId;
}

/// Vrai si l'URL est la page de retour PlopPlop (son paramètre `statut` n'est jamais cru).
bool isPaymentReturn(String url) {
  final uri = Uri.tryParse(url);
  return uri != null && uri.path.contains(Env.paymentReturnPath);
}

/// Page de paiement PlopPlop dans une WebView ; à la page de retour, on ferme et
/// on interroge le backend pour connaître le vrai statut du dépôt.
class PaymentWebViewScreen extends StatefulWidget {
  const PaymentWebViewScreen({required this.args, super.key});

  final PaymentArgs args;

  @override
  State<PaymentWebViewScreen> createState() => _PaymentWebViewScreenState();
}

class _PaymentWebViewScreenState extends State<PaymentWebViewScreen> {
  late final WebViewController _controller;
  int _progress = 0;
  bool _done = false;

  @override
  void initState() {
    super.initState();
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setNavigationDelegate(
        NavigationDelegate(
          onProgress: (value) {
            if (mounted) setState(() => _progress = value);
          },
          onNavigationRequest: (request) {
            if (isPaymentReturn(request.url)) {
              _finish();
              return NavigationDecision.prevent;
            }
            return NavigationDecision.navigate;
          },
          onPageStarted: (url) {
            if (isPaymentReturn(url)) _finish();
          },
        ),
      )
      ..loadRequest(Uri.parse(widget.args.url));
  }

  void _finish() {
    if (_done || !mounted) return;
    _done = true;
    final order = widget.args.orderId;
    context.pushReplacement(
      '/deposits/${widget.args.depositId}${order == null ? '' : '?order=$order'}',
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l10n;
    return Scaffold(
      appBar: AppBar(
        title: Text(l.paymentTitle),
        leading: IconButton(tooltip: l.close, icon: const Icon(Icons.close), onPressed: _finish),
        bottom: _progress < 100
            ? PreferredSize(
                preferredSize: const Size.fromHeight(3),
                child: LinearProgressIndicator(value: _progress / 100),
              )
            : null,
      ),
      body: WebViewWidget(controller: _controller),
    );
  }
}
