import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:flutter_app/core/api_error.dart';
import 'package:flutter_app/core/config.dart';
import 'package:flutter_app/models/journal_entry.dart';
import 'package:flutter_app/models/user.dart';

void main() {
  group('AppConfig', () {
    test('provides default local emulator API_BASE_URL', () {
      expect(AppConfig.apiBaseUrl, 'http://10.0.2.2:8000/api/v1');
    });
  });

  group('ApiError.fromResponse', () {
    test('parses backend ErrorOut envelope including field errors', () {
      final response = http.Response(
        jsonEncode({
          'detail': 'Request validation failed',
          'code': 'validation_error',
          'request_id': 'req-123',
          'errors': [
            {'field': 'content', 'message': 'String should have at least 1 character'},
          ],
        }),
        422,
        headers: {'x-request-id': 'req-123'},
      );

      final err = ApiError.fromResponse(response);
      expect(err.statusCode, 422);
      expect(err.code, 'validation_error');
      expect(err.detail, 'Request validation failed');
      expect(err.requestId, 'req-123');
      expect(err.errors.length, 1);
      expect(err.errors.first.field, 'content');
      expect(err.toString(), 'Request validation failed');
    });

    test('falls back gracefully on non-JSON proxy errors', () {
      final response = http.Response('Bad Gateway', 502);
      final err = ApiError.fromResponse(response);
      expect(err.statusCode, 502);
      expect(err.code, 'http_502');
      expect(err.detail, 'Bad Gateway');
    });
  });

  group('Models fromJson', () {
    test('User.fromJson parses TIMESTAMPTZ ISO-8601 string', () {
      final user = User.fromJson({
        'id': 7,
        'email': 'alice@example.com',
        'username': 'alice',
        'created_at': '2026-12-08T04:00:00+00:00',
      });
      expect(user.id, 7);
      expect(user.username, 'alice');
      expect(user.createdAt.isUtc, isTrue);
    });

    test('JournalEntry.fromJson parses full analyzed payload', () {
      final entry = JournalEntry.fromJson({
        'id': 42,
        'user_id': 7,
        'title': 'Good day',
        'content': 'Felt great',
        'mood_score': 0.85,
        'mood_category': 'great',
        'sentiment_label': 'joy',
        'dominant_topic': 'topic_0_work',
        'emotion_distribution': {'joy': 0.85},
        'topics_distribution': {'topic_0_work': 0.5},
        'analysis_status': 'analyzed',
        'created_at': '2026-12-08T04:00:00Z',
        'updated_at': '2026-12-08T04:01:00Z',
      });
      expect(entry.id, 42);
      expect(entry.moodCategory, 'great');
      expect(entry.moodEmoji, '😄');
      expect(entry.emotionDistribution?['joy'], 0.85);
    });
  });
}
