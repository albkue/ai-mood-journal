/// Shared human-readable formatters for ML topics, emotions, and trends.
class TopicLabels {
  static const Map<String, String> _labels = {
    'topic_0_good': 'Positivity & Growth',
    'topic_0_work': 'Work & Focus',
    'topic_1_thank': 'Gratitude',
    'topic_1_family': 'Family & Home',
    'topic_2_like': 'Preferences & Likes',
    'topic_3_look': 'Reflection & Perspective',
    'topic_4_problem': 'Problem Solving',
    'topic_5_youre': 'Relationships',
    'topic_6_sorry': 'Apology & Regret',
    'topic_7_time': 'Time & Persistence',
    'topic_8_much': 'Intentions & Play',
    'topic_9_name': 'Identity & Self',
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
    'general': 'General',
  };

  static String formatTopic(String rawTopic) {
    final mapped = _labels[rawTopic];
    if (mapped != null) return mapped;
    final cleaned = rawTopic
        .replaceFirst(RegExp(r'^topic_\d+_'), '')
        .replaceAll('_', ' ')
        .trim();
    if (cleaned.isEmpty) return 'General';
    return cleaned[0].toUpperCase() + cleaned.substring(1);
  }

  static String formatEmotion(String rawEmotion) {
    final trimmed = rawEmotion.trim().replaceAll('_', ' ');
    if (trimmed.isEmpty) return 'Neutral';
    return trimmed[0].toUpperCase() + trimmed.substring(1);
  }

  static String formatMoodTrend(String rawTrend) {
    switch (rawTrend.toLowerCase()) {
      case 'improving':
        return 'Improving';
      case 'declining':
        return 'Declining';
      case 'stable':
        return 'Stable';
      case 'no_data':
      case '':
        return 'No data';
      default:
        return formatEmotion(rawTrend);
    }
  }

  static String formatMoodCategory(String? category, double? score) {
    if (category != null && category.isNotEmpty) {
      return formatEmotion(category);
    }
    if (score == null) return 'Pending';
    if (score >= 0.8) return 'Great';
    if (score >= 0.6) return 'Good';
    if (score >= 0.4) return 'Okay';
    if (score >= 0.2) return 'Low';
    return 'Rough';
  }
}
