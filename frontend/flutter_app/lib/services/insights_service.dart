import 'dart:convert';
import '../models/insights.dart';
import 'api_service.dart';

/// Injectable repository for mood insights & daily trend series.
abstract class InsightsRepository {
  Future<MoodTrends> getSummary({int days = 30});
  Future<List<DailyInsight>> getDailyInsights();
}

class HttpInsightsRepository implements InsightsRepository {
  const HttpInsightsRepository();

  @override
  Future<MoodTrends> getSummary({int days = 30}) async {
    final response = await ApiService.get('/insights/summary?days=$days');
    if (response.statusCode == 200) {
      return MoodTrends.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw ApiService.parseError(response);
  }

  @override
  Future<List<DailyInsight>> getDailyInsights() async {
    final response = await ApiService.get('/insights/daily');
    if (response.statusCode == 200) {
      final decoded = jsonDecode(response.body);
      final rawList = decoded is Map<String, dynamic>
          ? decoded['daily_insights']
          : decoded;
      if (rawList is List) {
        return rawList
            .whereType<Map<String, dynamic>>()
            .map(DailyInsight.fromJson)
            .toList();
      }
      return const [];
    }
    throw ApiService.parseError(response);
  }
}
