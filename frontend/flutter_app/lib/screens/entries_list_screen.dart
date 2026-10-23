import 'package:flutter/material.dart';
import '../services/api_service.dart';
import 'dart:convert';

class EntriesListScreen extends StatefulWidget {
  const EntriesListScreen({super.key});

  @override
  State<EntriesListScreen> createState() => _EntriesListScreenState();
}

class _EntriesListScreenState extends State<EntriesListScreen> {
  List<Map<String, dynamic>> _entries = [];
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _loadEntries();
  }

  Future<void> _loadEntries() async {
    try {
      final response = await ApiService.get('/journal/entries');
      if (response.statusCode == 200) {
        final List data = jsonDecode(response.body);
        setState(() {
          _entries = data.cast<Map<String, dynamic>>();
          _isLoading = false;
        });
      } else {
        setState(() => _isLoading = false);
      }
    } catch (e) {
      setState(() => _isLoading = false);
    }
  }

  Color _getStatusColor(String status) {
    switch (status) {
      case 'analyzed':
        return Colors.green;
      case 'pending':
        return Colors.orange;
      case 'failed':
        return Colors.red;
      default:
        return Colors.grey;
    }
  }

  IconData _getStatusIcon(String status) {
    switch (status) {
      case 'analyzed':
        return Icons.check_circle;
      case 'pending':
        return Icons.hourglass_top;
      case 'failed':
        return Icons.error;
      default:
        return Icons.help;
    }
  }

  String _formatDate(String dateStr) {
    try {
      final date = DateTime.parse(dateStr);
      return '${date.day}/${date.month}/${date.year}';
    } catch (e) {
      return dateStr;
    }
  }

  /// Map raw LDA topic names to human-readable labels
  String _getReadableTopic(String rawTopic) {
    const Map<String, String> topicLabels = {
      'topic_0_good': 'Positivity & Growth',
      'topic_1_thank': 'Gratitude',
      'topic_2_like': 'Preferences & Likes',
      'topic_3_look': 'Appearance & Opinion',
      'topic_4_problem': 'Problem Solving',
      'topic_5_youre': 'Relationships',
      'topic_6_sorry': 'Apology & Regret',
      'topic_7_time': 'Time & Persistence',
      'topic_8_much': 'Intentions & Play',
      'topic_9_name': 'Identity & Judgment',
      'topic_10_well': 'Work & Achievement',
      'topic_11_day': 'Daily Life & Friends',
      'topic_12_dont': 'Desires & Boundaries',
      'topic_13_one': 'Self Improvement',
      'topic_14_people': 'Social Thoughts',
      'topic_15_long': 'Media & Curiosity',
      'topic_16_said': 'Communication',
      'topic_17_thanks': 'Appreciation',
      'topic_18_thats': 'Agreement',
      'topic_19_love': 'Love & Affection',
    };
    return topicLabels[rawTopic] ??
        rawTopic.replaceAll('topic_', '').replaceAll('_', ' ');
  }

  /// Build emotion chips from distribution map, showing top 3
  List<Widget> _buildEmotionChips(Map<String, dynamic> distribution) {
    final sorted = distribution.entries.toList()
      ..sort((a, b) => (b.value as num).compareTo(a.value as num));
    final top3 = sorted.take(3);

    return top3.map((entry) {
      final pct = ((entry.value as num) * 100).toStringAsFixed(0);
      return Chip(
        label: Text(
          '${entry.key} ${pct}%',
          style: const TextStyle(fontSize: 11),
        ),
        backgroundColor: Colors.purple[50],
      );
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_entries.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.book, size: 64, color: Colors.grey),
            const SizedBox(height: 16),
            const Text(
              'No entries yet',
              style: TextStyle(fontSize: 18, color: Colors.grey),
            ),
            const SizedBox(height: 8),
            const Text(
              'Start writing your first journal entry!',
              style: TextStyle(color: Colors.grey),
            ),
            const SizedBox(height: 16),
            ElevatedButton.icon(
              onPressed: _loadEntries,
              icon: const Icon(Icons.refresh),
              label: const Text('Refresh'),
            ),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadEntries,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _entries.length,
        itemBuilder: (context, index) {
          final entry = _entries[index];
          final status = entry['analysis_status'] ?? 'pending';
          final moodScore = entry['mood_score'];
          final topic = entry['dominant_topic'];

          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          entry['title'] ?? 'Untitled',
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 16,
                          ),
                        ),
                      ),
                      // Analysis status badge
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: _getStatusColor(status).withOpacity(0.1),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              _getStatusIcon(status),
                              size: 14,
                              color: _getStatusColor(status),
                            ),
                            const SizedBox(width: 4),
                            Text(
                              status,
                              style: TextStyle(
                                fontSize: 12,
                                color: _getStatusColor(status),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    entry['content'] != null && entry['content'].length > 100
                        ? '${entry['content'].substring(0, 100)}...'
                        : entry['content'] ?? '',
                    style: const TextStyle(color: Colors.black87),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          _formatDate(entry['created_at'] ?? ''),
                          style: const TextStyle(
                            color: Colors.grey,
                            fontSize: 12,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Align(
                          alignment: Alignment.centerRight,
                          child: Wrap(
                            spacing: 4,
                            runSpacing: 4,
                            alignment: WrapAlignment.start,
                            crossAxisAlignment: WrapCrossAlignment.start,
                            children: [
                              if (moodScore != null)
                                Chip(
                                  label: Text(moodScore.toStringAsFixed(1)),
                                  backgroundColor: moodScore > 0.5
                                      ? Colors.green[100]
                                      : Colors.orange[100],
                                ),
                              // Show top 3 emotions from distribution
                              if (entry['emotion_distribution'] != null)
                                ..._buildEmotionChips(
                                  entry['emotion_distribution']
                                      as Map<String, dynamic>,
                                ),
                              if (topic != null)
                                Chip(
                                  label: Text(
                                    _getReadableTopic(topic),
                                    style: const TextStyle(fontSize: 11),
                                  ),
                                  backgroundColor: Colors.blue[50],
                                ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
