/// Mirrors backend: schemas.JournalEntry
class JournalEntry {
  final int id;
  final int userId;
  final String title;
  final String content;
  final double? moodScore;
  final String? moodCategory; // great | good | okay | low | rough
  final String? sentimentLabel; // Top emotion
  final String? dominantTopic; // Top topic
  final Map<String, double>?
  emotionDistribution; // {"joy": 0.6, "excitement": 0.2}
  final Map<String, double>? topicsDistribution; // {"topic_7_time": 0.15}
  final String? combinedInsight;
  final String analysisStatus; // pending | analyzed | failed
  final DateTime createdAt;
  final DateTime updatedAt;

  JournalEntry({
    required this.id,
    required this.userId,
    this.title = "",
    required this.content,
    this.moodScore,
    this.moodCategory,
    this.sentimentLabel,
    this.dominantTopic,
    this.emotionDistribution,
    this.topicsDistribution,
    this.combinedInsight,
    this.analysisStatus = "pending",
    required this.createdAt,
    required this.updatedAt,
  });

  factory JournalEntry.fromJson(Map<String, dynamic> json) {
    return JournalEntry(
      id: json['id'] as int,
      userId: json['user_id'] as int,
      title: json['title'] as String? ?? "",
      content: json['content'] as String,
      moodScore: (json['mood_score'] as num?)?.toDouble(),
      moodCategory: json['mood_category'] as String?,
      sentimentLabel: json['sentiment_label'] as String?,
      dominantTopic: json['dominant_topic'] as String?,
      emotionDistribution: _parseDoubleMap(json['emotion_distribution']),
      topicsDistribution: _parseDoubleMap(json['topics_distribution']),
      combinedInsight: json['combined_insight'] as String?,
      analysisStatus: json['analysis_status'] as String? ?? "pending",
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }

  Map<String, dynamic> toJson() {
    return {'title': title, 'content': content};
  }

  /// Get mood emoji for mood category
  String get moodEmoji {
    switch (moodCategory) {
      case 'great':
        return '😄';
      case 'good':
        return '🙂';
      case 'okay':
        return '😐';
      case 'low':
        return '😔';
      case 'rough':
        return '😢';
      default:
        return '❓';
    }
  }

  /// Get analysis status badge color
  String get statusColor {
    switch (analysisStatus) {
      case 'analyzed':
        return 'green';
      case 'pending':
        return 'orange';
      case 'failed':
        return 'red';
      default:
        return 'grey';
    }
  }

  static Map<String, double>? _parseDoubleMap(dynamic value) {
    if (value == null) return null;
    if (value is Map) {
      return value.map((k, v) => MapEntry(k.toString(), (v as num).toDouble()));
    }
    return null;
  }
}
