import 'dart:convert';
import '../models/journal_entry.dart';
import 'api_service.dart';

/// Injectable repository for journal entry CRUD and analysis retry.
abstract class JournalRepository {
  Future<List<JournalEntry>> listEntries({int skip = 0, int limit = 100});
  Future<JournalEntry> createEntry({required String title, required String content});
  Future<JournalEntry> updateEntry({
    required int id,
    String? title,
    String? content,
  });
  Future<void> deleteEntry(int id);
  Future<void> retryAnalysis(int id);
}

class HttpJournalRepository implements JournalRepository {
  const HttpJournalRepository();

  @override
  Future<List<JournalEntry>> listEntries({int skip = 0, int limit = 100}) async {
    final response = await ApiService.get('/journal/entries?skip=$skip&limit=$limit');
    if (response.statusCode == 200) {
      final decoded = jsonDecode(response.body);
      if (decoded is List) {
        return decoded
            .whereType<Map<String, dynamic>>()
            .map(JournalEntry.fromJson)
            .toList();
      }
      return const [];
    }
    throw ApiService.parseError(response);
  }

  @override
  Future<JournalEntry> createEntry({
    required String title,
    required String content,
  }) async {
    final response = await ApiService.post('/journal/entries', {
      'title': title,
      'content': content,
    });
    if (response.statusCode == 200 || response.statusCode == 201) {
      return JournalEntry.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw ApiService.parseError(response);
  }

  @override
  Future<JournalEntry> updateEntry({
    required int id,
    String? title,
    String? content,
  }) async {
    final body = <String, dynamic>{};
    if (title != null) body['title'] = title;
    if (content != null) body['content'] = content;

    final response = await ApiService.put('/journal/entries/$id', body);
    if (response.statusCode == 200) {
      return JournalEntry.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw ApiService.parseError(response);
  }

  @override
  Future<void> deleteEntry(int id) async {
    final response = await ApiService.delete('/journal/entries/$id');
    if (response.statusCode == 200 || response.statusCode == 204) {
      return;
    }
    throw ApiService.parseError(response);
  }

  @override
  Future<void> retryAnalysis(int id) async {
    final response = await ApiService.post('/journal/entries/$id/retry-analysis', {});
    if (response.statusCode == 200 || response.statusCode == 202) {
      return;
    }
    throw ApiService.parseError(response);
  }
}
