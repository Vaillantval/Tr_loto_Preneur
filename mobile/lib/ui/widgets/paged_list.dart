import 'package:material_ui/material_ui.dart';

import '../../core/api/api_client.dart';
import '../format.dart';
import 'common.dart';

/// Liste paginée par curseur : tirer pour actualiser, chargement de la suite en fin de liste.
class PagedList<T> extends StatefulWidget {
  const PagedList({
    required this.load,
    required this.itemBuilder,
    required this.emptyMessage,
    this.header,
    super.key,
  });

  final Future<Paginated<T>> Function(String? next) load;
  final Widget Function(BuildContext context, T item) itemBuilder;
  final String emptyMessage;
  final Widget? header;

  @override
  State<PagedList<T>> createState() => PagedListState<T>();
}

class PagedListState<T> extends State<PagedList<T>> {
  final _items = <T>[];
  String? _next;
  bool _loading = false;
  bool _loaded = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    refresh();
  }

  Future<void> refresh() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await widget.load(null);
      if (!mounted) return;
      setState(() {
        _items
          ..clear()
          ..addAll(page.results);
        _next = page.next;
        _loaded = true;
      });
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _more() async {
    if (_loading || _next == null) return;
    setState(() => _loading = true);
    try {
      final page = await widget.load(_next);
      if (!mounted) return;
      setState(() {
        _items.addAll(page.results);
        _next = page.next;
      });
    } catch (error) {
      if (mounted) context.showMessage(errorMessage(context, error), error: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!_loaded && _error != null) return ErrorView(error: _error!, onRetry: refresh);
    if (!_loaded) return const Center(child: CircularProgressIndicator());
    final header = widget.header;
    final extra = header == null ? 0 : 1;
    return RefreshIndicator(
      onRefresh: refresh,
      child: NotificationListener<ScrollNotification>(
        onNotification: (n) {
          if (n.metrics.extentAfter < 300) _more();
          return false;
        },
        child: ListView.builder(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          itemCount: _items.isEmpty ? extra + 1 : _items.length + extra + (_next != null ? 1 : 0),
          itemBuilder: (context, index) {
            if (header != null && index == 0) return header;
            final i = index - extra;
            if (_items.isEmpty) return EmptyView(message: widget.emptyMessage);
            if (i >= _items.length) {
              return const Padding(
                padding: EdgeInsets.all(16),
                child: Center(child: CircularProgressIndicator()),
              );
            }
            return widget.itemBuilder(context, _items[i]);
          },
        ),
      ),
    );
  }
}
