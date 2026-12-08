/// Mirrors backend: GET /insights/summary response
class MoodTrends {
  final int totalEntries;
  final double averageMood;
  final String moodTrend; // improving | declining | stable | no_data
  final double moodVolatility;
  final String? bestDay;
  final String? worstDay;
  final Map<String, int> emotionsDistribution;
  final Map<String, double> topicsDistribution;
  final int periodDays;

  MoodTrends({
    this.totalEntries = 0,
    this.averageMood = 0.0,
    this.moodTrend = "no_data",
    this.moodVolatility = 0.0,
    this.bestDay,
    this.worstDay,
    this.emotionsDistribution = const {},
    this.topicsDistribution = const {},
    this.periodDays = 30,
  });

  factory MoodTrends.fromJson(Map<String, dynamic> json) {
    return MoodTrends(
      totalEntries: json['total_entries'] as int? ?? 0,
      averageMood: (json['average_mood'] as num?)?.toDouble() ?? 0.0,
      moodTrend: json['mood_trend'] as String? ?? "no_data",
      moodVolatility: (json['mood_volatility'] as num?)?.toDouble() ?? 0.0,
      bestDay: json['best_day'] as String?,
      worstDay: json['worst_day'] as String?,
      emotionsDistribution: _parseIntMap(json['emotions_distribution']),
      topicsDistribution: _parseDoubleMap(json['topics_distribution']),
      periodDays: json['period_days'] as int? ?? 30,
    );
  }

  static Map<String, int> _parseIntMap(dynamic value) {
    if (value == null) return {};
    if (value is Map) {
      return value.map((k, v) => MapEntry(k.toString(), (v as num).toInt()));
    }
    return {};
  }

  static Map<String, double> _parseDoubleMap(dynamic value) {
    if (value == null) return {};
    if (value is Map) {
      return value.map((k, v) => MapEntry(k.toString(), (v as num).toDouble()));
    }
    return {};
  }
}

/// Mirrors backend: GET /insights/daily response
class DailyInsight {
  final String date;
  final int entriesCount;
  final double averageMood;
  final Map<String, int> emotions;
  final String dominantTopic;

  DailyInsight({
    required this.date,
    this.entriesCount = 0,
    this.averageMood = 0.0,
    this.emotions = const {},
    this.dominantTopic = "general",
  });

  factory DailyInsight.fromJson(Map<String, dynamic> json) {
    final emotions = <String, int>{};
    if (json['emotions'] is Map) {
      (json['emotions'] as Map).forEach((k, v) {
        emotions[k.toString()] = (v as num).toInt();
      });
    }

    return DailyInsight(
      date: json['date'] as String,
      entriesCount: json['entries_count'] as int? ?? 0,
      averageMood: (json['average_mood'] as num?)?.toDouble() ?? 0.0,
      emotions: emotions,
      dominantTopic: json['dominant_topic'] as String? ?? "general",
    );
  }
}

/// Mirrors backend: GET /insights/streaks response
class MoodStreaks {
  final int currentStreak;
  final int longestStreak;
  final int goodDays;
  final int totalDays;
  final double goodDayPercentage;

  MoodStreaks({
    this.currentStreak = 0,
    this.longestStreak = 0,
    this.goodDays = 0,
    this.totalDays = 0,
    this.goodDayPercentage = 0.0,
  });

  factory MoodStreaks.fromJson(Map<String, dynamic> json) {
    return MoodStreaks(
      currentStreak: json['current_streak'] as int? ?? 0,
      longestStreak: json['longest_streak'] as int? ?? 0,
      goodDays: json['good_days'] as int? ?? 0,
      totalDays: json['total_days'] as int? ?? 0,
      goodDayPercentage:
          (json['good_day_percentage'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

/// Mirrors backend: GET /insights/time-of-day response
class TimeOfDayEffects {
  final TimeOfDayMood morning;
  final TimeOfDayMood afternoon;
  final TimeOfDayMood evening;
  final TimeOfDayMood night;

  TimeOfDayEffects({
    TimeOfDayMood? morning,
    TimeOfDayMood? afternoon,
    TimeOfDayMood? evening,
    TimeOfDayMood? night,
  }) : morning = morning ?? TimeOfDayMood(),
       afternoon = afternoon ?? TimeOfDayMood(),
       evening = evening ?? TimeOfDayMood(),
       night = night ?? TimeOfDayMood();

  factory TimeOfDayEffects.fromJson(Map<String, dynamic> json) {
    return TimeOfDayEffects(
      morning: json['morning'] != null
          ? TimeOfDayMood.fromJson(json['morning'])
          : null,
      afternoon: json['afternoon'] != null
          ? TimeOfDayMood.fromJson(json['afternoon'])
          : null,
      evening: json['evening'] != null
          ? TimeOfDayMood.fromJson(json['evening'])
          : null,
      night: json['night'] != null
          ? TimeOfDayMood.fromJson(json['night'])
          : null,
    );
  }
}

class TimeOfDayMood {
  final double avgMood;
  final int count;
  final String dominantEmotion;

  TimeOfDayMood({
    this.avgMood = 0.0,
    this.count = 0,
    this.dominantEmotion = "no_data",
  });

  factory TimeOfDayMood.fromJson(Map<String, dynamic> json) {
    return TimeOfDayMood(
      avgMood: (json['avg_mood'] as num?)?.toDouble() ?? 0.0,
      count: json['count'] as int? ?? 0,
      dominantEmotion: json['dominant_emotion'] as String? ?? "no_data",
    );
  }
}

/// Mirrors backend: GET /insights/weekly response
class WeeklyPatterns {
  final double weekdayAvg;
  final double weekendAvg;
  final Map<String, DayMood> byDay;
  final String bestDayOfWeek;
  final String worstDayOfWeek;

  WeeklyPatterns({
    this.weekdayAvg = 0.0,
    this.weekendAvg = 0.0,
    this.byDay = const {},
    this.bestDayOfWeek = "no_data",
    this.worstDayOfWeek = "no_data",
  });

  factory WeeklyPatterns.fromJson(Map<String, dynamic> json) {
    final byDay = <String, DayMood>{};
    if (json['by_day'] is Map) {
      (json['by_day'] as Map).forEach((k, v) {
        byDay[k.toString()] = DayMood.fromJson(v as Map<String, dynamic>);
      });
    }

    return WeeklyPatterns(
      weekdayAvg: (json['weekday_avg'] as num?)?.toDouble() ?? 0.0,
      weekendAvg: (json['weekend_avg'] as num?)?.toDouble() ?? 0.0,
      byDay: byDay,
      bestDayOfWeek: json['best_day_of_week'] as String? ?? "no_data",
      worstDayOfWeek: json['worst_day_of_week'] as String? ?? "no_data",
    );
  }
}

class DayMood {
  final double avgMood;
  final int count;

  DayMood({this.avgMood = 0.0, this.count = 0});

  factory DayMood.fromJson(Map<String, dynamic> json) {
    return DayMood(
      avgMood: (json['avg_mood'] as num?)?.toDouble() ?? 0.0,
      count: json['count'] as int? ?? 0,
    );
  }
}
