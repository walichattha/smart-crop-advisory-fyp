// Smart Crop Advisory - prototype screen.
// Pick a district -> calls GET /recommend on the FastAPI backend -> shows the crops ranked.
//
// API address is chosen automatically:
//   Android emulator -> http://10.0.2.2:8000   (the emulator's name for your PC)
//   Chrome / web     -> http://127.0.0.1:8000
//   Real phone (same Wi-Fi): run with --dart-define=API_URL=http://<your-PC-IP>:8000
import 'dart:convert';
import 'package:flutter/foundation.dart' show kIsWeb, defaultTargetPlatform, TargetPlatform;
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

const String _apiFromEnv = String.fromEnvironment('API_URL');

String get apiUrl {
  if (_apiFromEnv.isNotEmpty) return _apiFromEnv;
  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) return 'http://10.0.2.2:8000';
  return 'http://127.0.0.1:8000';
}

void main() => runApp(const CropAdvisoryApp());

class CropAdvisoryApp extends StatelessWidget {
  const CropAdvisoryApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Smart Crop Advisory',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(colorSchemeSeed: const Color(0xFF2E6B3F), useMaterial3: true),
      home: const RecommendScreen(),
    );
  }
}

class RecommendScreen extends StatefulWidget {
  const RecommendScreen({super.key});

  @override
  State<RecommendScreen> createState() => _RecommendScreenState();
}

class _RecommendScreenState extends State<RecommendScreen> {
  List<String> _districts = [];
  String? _selected;
  Map<String, dynamic>? _result;
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadDistricts();
  }

  Future<void> _loadDistricts() async {
    setState(() { _loading = true; _error = null; });
    try {
      final r = await http.get(Uri.parse('$apiUrl/districts')).timeout(const Duration(seconds: 15));
      if (r.statusCode != 200) throw Exception('HTTP ${r.statusCode}: ${r.body}');
      final data = jsonDecode(r.body) as Map<String, dynamic>;
      setState(() => _districts = List<String>.from(data['districts'] as List));
    } catch (e) {
      setState(() => _error = 'Cannot reach the API at $apiUrl.\nIs uvicorn running?\n\n$e');
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _recommend(String district) async {
    setState(() { _loading = true; _error = null; _result = null; });
    try {
      final uri = Uri.parse('$apiUrl/recommend').replace(queryParameters: {'district': district});
      final r = await http.get(uri).timeout(const Duration(seconds: 30));
      if (r.statusCode != 200) throw Exception('HTTP ${r.statusCode}: ${r.body}');
      setState(() => _result = jsonDecode(r.body) as Map<String, dynamic>);
    } catch (e) {
      setState(() => _error = 'Request failed.\n\n$e');
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Smart Crop Advisory')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Autocomplete<String>(
              optionsBuilder: (v) => v.text.isEmpty
                  ? _districts
                  : _districts.where((d) => d.toLowerCase().contains(v.text.toLowerCase())),
              onSelected: (d) {
                setState(() => _selected = d);
                _recommend(d);
              },
              fieldViewBuilder: (context, controller, focus, onSubmit) => TextField(
                controller: controller,
                focusNode: focus,
                decoration: InputDecoration(
                  labelText: _districts.isEmpty ? 'Loading districts...' : 'District (${_districts.length})',
                  hintText: 'Type a district, e.g. Faisalabad',
                  border: const OutlineInputBorder(),
                  prefixIcon: const Icon(Icons.location_on_outlined),
                ),
              ),
            ),
            const SizedBox(height: 16),
            if (_loading) const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
            if (_error != null) _ErrorBox(message: _error!, onRetry: _districts.isEmpty ? _loadDistricts : () => _recommend(_selected!)),
            if (_result != null) ..._buildResult(_result!),
          ],
        ),
      ),
    );
  }

  List<Widget> _buildResult(Map<String, dynamic> res) {
    final results = (res['results'] as List? ?? []).cast<Map<String, dynamic>>();
    final unavailable = (res['unavailable'] as List? ?? []).cast<Map<String, dynamic>>();
    final notes = (res['notes'] as List? ?? []).cast<String>();
    return [
      Text('Crops for ${res['district']}', style: Theme.of(context).textTheme.titleLarge),
      Text('Ranked by probability of "suitable"', style: Theme.of(context).textTheme.bodySmall),
      const SizedBox(height: 8),
      for (final r in results) _CropCard(data: r),
      for (final u in unavailable)
        Card(
          child: ListTile(
            leading: const Icon(Icons.help_outline),
            title: Text(_title(u['crop'] as String)),
            subtitle: Text('Not available: ${u['reason']}'),
          ),
        ),
      const SizedBox(height: 12),
      ExpansionTile(
        title: const Text('About these results'),
        children: [for (final n in notes) ListTile(dense: true, leading: const Icon(Icons.info_outline, size: 18), title: Text(n))],
      ),
    ];
  }
}

String _title(String s) => s.isEmpty ? s : s[0].toUpperCase() + s.substring(1);

class _CropCard extends StatelessWidget {
  const _CropCard({required this.data});
  final Map<String, dynamic> data;

  static const _colors = {
    'suitable': Color(0xFF2E7D32),
    'marginal': Color(0xFFF9A825),
    'not_suitable': Color(0xFFC62828),
  };

  @override
  Widget build(BuildContext context) {
    final cls = data['suitability_class'] as String;
    final probs = (data['probabilities'] as Map).map((k, v) => MapEntry(k as String, (v as num).toDouble()));
    final pSuit = probs['suitable'] ?? 0.0;
    final yieldVal = data['predicted_yield'];
    final unit = data['yield_unit'] ?? '';
    final color = _colors[cls] ?? Colors.grey;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Expanded(child: Text(_title(data['crop'] as String), style: Theme.of(context).textTheme.titleMedium)),
              Chip(
                label: Text(cls.replaceAll('_', ' '), style: const TextStyle(color: Colors.white)),
                backgroundColor: color,
              ),
            ]),
            const SizedBox(height: 6),
            Text('Chance of "suitable": ${(pSuit * 100).toStringAsFixed(0)}%'),
            const SizedBox(height: 4),
            LinearProgressIndicator(value: pSuit, minHeight: 6, color: color, backgroundColor: color.withValues(alpha: 0.15)),
            const SizedBox(height: 8),
            if (yieldVal != null) Text('Predicted yield: $yieldVal $unit'),
            Text('Based on ${data['basis_year']} data', style: Theme.of(context).textTheme.bodySmall),
          ],
        ),
      ),
    );
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Card(
      color: Theme.of(context).colorScheme.errorContainer,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(message),
          const SizedBox(height: 8),
          FilledButton(onPressed: onRetry, child: const Text('Retry')),
        ]),
      ),
    );
  }
}
