import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';
import '../services/api_service.dart';
import 'dart:convert';

class InsightsScreen extends StatefulWidget {
  const InsightsScreen({super.key});

  @override
  State<InsightsScreen> createState() => _InsightsScreenState();
}

class _InsightsScreenState extends State<InsightsScreen> {
  bool _isLoading = true;
  int _totalEntries = 0;
  double _averageMood = 0.0;
  String _moodTrend = 'No data';
  List<Map<String, dynamic>> _dailyInsights = [];
  Map<String, int> _emotionsDist = {};
  Map<String, double> _topicsDist = {};

  @override
  void initState() {
    super.initState();
    _loadInsights();
  }

  Future<void> _loadInsights() async {
    try {
      final response = await ApiService.get('/insights/summary');
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        setState(() {
          _totalEntries = data['total_entries'] ?? 0;
          _averageMood = (data['average_mood'] ?? 0.0).toDouble();
          _moodTrend = data['mood_trend'] ?? 'No data';
          _emotionsDist = Map<String, int>.from(data['emotions_distribution'] ?? {});
          _topicsDist = Map<String, double>.from(data['topics_distribution'] ?? {});
          _isLoading = false;
        });
      } else {
        setState(() => _isLoading = false);
      }
    } catch (e) {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _loadDailyInsights() async {
    try {
      final response = await ApiService.get('/insights/daily');
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        setState(() {
          _dailyInsights = List<Map<String, dynamic>>.from(data['daily_insights'] ?? []);
        });
      }
    } catch (e) {
      // ignore
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    return RefreshIndicator(
      onRefresh: () async {
        await _loadInsights();
        await _loadDailyInsights();
      },
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildStatCard('Total Entries', _totalEntries.toString(), Icons.book, Colors.blue),
            const SizedBox(height: 12),
            _buildStatCard('Average Mood', _averageMood > 0 ? _averageMood.toStringAsFixed(1) : '-', Icons.sentiment_satisfied, Colors.green),
            const SizedBox(height: 12),
            _buildStatCard('Mood Trend', _moodTrend, Icons.trending_up, Colors.orange),
            const SizedBox(height: 24),
            if (_totalEntries > 0) ...[
              const Text('Mood Over Time', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 16),
              SizedBox(height: 200, child: _buildMoodChart()),
              const SizedBox(height: 24),
              if (_emotionsDist.isNotEmpty) ...[
                const Text('Emotions Distribution', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: _emotionsDist.entries.map((e) => Chip(
                    label: Text('${e.key}: ${e.value}'),
                    backgroundColor: Colors.purple[50],
                  )).toList(),
                ),
                const SizedBox(height: 16),
              ],
              if (_topicsDist.isNotEmpty) ...[
                const Text('Topics Distribution', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: _topicsDist.entries.take(5).map((e) => Chip(
                    label: Text('${e.key.replaceAll('topic_', '')}: ${(e.value * 100).toStringAsFixed(0)}%'),
                    backgroundColor: Colors.blue[50],
                  )).toList(),
                ),
                const SizedBox(height: 16),
              ],
            ] else ...[
              const Center(
                child: Column(
                  children: [
                    SizedBox(height: 48),
                    Icon(Icons.insights, size: 64, color: Colors.grey),
                    SizedBox(height: 16),
                    Text('No insights yet', style: TextStyle(fontSize: 18, color: Colors.grey)),
                    SizedBox(height: 8),
                    Text('Write some journal entries to see your mood trends!', style: TextStyle(color: Colors.grey), textAlign: TextAlign.center),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildStatCard(String title, String value, IconData icon, Color color) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: color.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: color, size: 32),
            ),
            const SizedBox(width: 16),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontSize: 14, color: Colors.grey)),
                const SizedBox(height: 4),
                Text(value, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMoodChart() {
    // Sample data - will be replaced with real data from API
    return LineChart(
      LineChartData(
        gridData: const FlGridData(show: false),
        titlesData: const FlTitlesData(show: false),
        borderData: FlBorderData(show: false),
        lineBarsData: [
          LineChartBarData(
            spots: const [
              FlSpot(0, 0.5),
              FlSpot(1, 0.7),
              FlSpot(2, 0.6),
              FlSpot(3, 0.8),
              FlSpot(4, 0.9),
            ],
            isCurved: true,
            color: Colors.deepPurple,
            barWidth: 3,
            dotData: const FlDotData(show: true),
          ),
        ],
      ),
    );
  }
}
