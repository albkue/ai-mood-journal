import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_app/core/api_error.dart';
import 'package:flutter_app/core/topic_labels.dart';
import 'package:flutter_app/main.dart';
import 'package:flutter_app/models/insights.dart';
import 'package:flutter_app/models/journal_entry.dart';
import 'package:flutter_app/models/user.dart';
import 'package:flutter_app/providers/auth_provider.dart';
import 'package:flutter_app/services/insights_service.dart';
import 'package:flutter_app/services/journal_service.dart';

class _FakeJournalRepo implements JournalRepository {
  List<JournalEntry> entries;
  bool failList = false;
  int retryCalls = 0;
  int deleteCalls = 0;
  int updateCalls = 0;

  _FakeJournalRepo({List<JournalEntry>? entries})
      : entries = entries ?? [];

  @override
  Future<List<JournalEntry>> listEntries({int skip = 0, int limit = 100}) async {
    if (failList) {
      throw const ApiError(
        statusCode: 503,
        code: 'service_unavailable',
        detail: 'Backend temporarily unavailable',
      );
    }
    return List.of(entries);
  }

  @override
  Future<JournalEntry> createEntry({
    required String title,
    required String content,
  }) async {
    final created = JournalEntry(
      id: entries.length + 1,
      userId: 1,
      title: title,
      content: content,
      analysisStatus: 'pending',
      createdAt: DateTime.utc(2026, 12, 8, 9, 0),
      updatedAt: DateTime.utc(2026, 12, 8, 9, 0),
    );
    entries.insert(0, created);
    return created;
  }

  @override
  Future<JournalEntry> updateEntry({
    required int id,
    String? title,
    String? content,
  }) async {
    updateCalls++;
    final idx = entries.indexWhere((e) => e.id == id);
    final old = entries[idx];
    final updated = JournalEntry(
      id: old.id,
      userId: old.userId,
      title: title ?? old.title,
      content: content ?? old.content,
      analysisStatus: 'pending',
      createdAt: old.createdAt,
      updatedAt: DateTime.utc(2026, 12, 8, 10, 0),
    );
    entries[idx] = updated;
    return updated;
  }

  @override
  Future<void> deleteEntry(int id) async {
    deleteCalls++;
    entries.removeWhere((e) => e.id == id);
  }

  @override
  Future<void> retryAnalysis(int id) async {
    retryCalls++;
  }
}

class _FakeInsightsRepo implements InsightsRepository {
  MoodTrends summary;
  List<DailyInsight> daily;
  bool fail = false;

  _FakeInsightsRepo({MoodTrends? summary, List<DailyInsight>? daily})
      : summary = summary ?? MoodTrends(),
        daily = daily ?? const [];

  @override
  Future<MoodTrends> getSummary({int days = 30}) async {
    if (fail) {
      throw const ApiError(
        statusCode: 500,
        code: 'internal_error',
        detail: 'Insights service error',
      );
    }
    return summary;
  }

  @override
  Future<List<DailyInsight>> getDailyInsights() async {
    if (fail) {
      throw const ApiError(
        statusCode: 500,
        code: 'internal_error',
        detail: 'Insights service error',
      );
    }
    return List.of(daily);
  }
}

AuthProvider _unauthedProvider({
  Future<String> Function(String, String)? loginFn,
}) {
  return AuthProvider(
    initialToken: null,
    initialInitializing: false,
    loginFn: loginFn ?? (u, p) async => 'fake-access-token',
    registerFn: (e, u, p) async => User(
      id: 1,
      email: e,
      username: u,
      createdAt: DateTime.utc(2026, 12, 8),
    ),
    logoutFn: () async {},
    getTokenFn: () async => null,
  );
}

AuthProvider _authedProvider() {
  return AuthProvider(
    initialToken: 'fake-access-token',
    initialInitializing: false,
    logoutFn: () async {},
    getTokenFn: () async => 'fake-access-token',
  );
}

void main() {
  group('TopicLabels', () {
    test('formats topics, emotions, and trends cleanly', () {
      expect(TopicLabels.formatTopic('topic_7_time'), 'Time & Persistence');
      expect(TopicLabels.formatTopic('topic_99_custom_tag'), 'Custom tag');
      expect(TopicLabels.formatMoodTrend('no_data'), 'No data');
      expect(TopicLabels.formatMoodTrend('improving'), 'Improving');
      expect(TopicLabels.formatEmotion('joy'), 'Joy');
    });
  });

  group('Login & Register UX', () {
    testWidgets('shows password toggle, inline error banner, and handles small screens', (tester) async {
      tester.view.physicalSize = const Size(360, 560);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      final auth = _unauthedProvider(
        loginFn: (_, _) async => throw const ApiError(
          statusCode: 401,
          code: 'invalid_credentials',
          detail: 'Incorrect username or password',
        ),
      );

      await tester.pumpWidget(
        MyApp(
          authProvider: auth,
          journalRepository: _FakeJournalRepo(),
          insightsRepository: _FakeInsightsRepo(),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Mood Journal'), findsOneWidget);
      expect(find.byTooltip('Show password'), findsOneWidget);

      await tester.tap(find.byTooltip('Show password'));
      await tester.pump();
      expect(find.byTooltip('Hide password'), findsOneWidget);

      await tester.enterText(find.byType(TextFormField).at(0), 'alice');
      await tester.enterText(find.byType(TextFormField).at(1), 'wrongpass');
      await tester.tap(find.text('Sign in'));
      await tester.pumpAndSettle();

      expect(find.text('Incorrect username or password'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('Register validates password mismatch inline', (tester) async {
      await tester.pumpWidget(
        MyApp(
          authProvider: _unauthedProvider(),
          journalRepository: _FakeJournalRepo(),
          insightsRepository: _FakeInsightsRepo(),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('New here? Create an account'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byType(TextFormField).at(0), 'a@example.com');
      await tester.enterText(find.byType(TextFormField).at(1), 'alice');
      await tester.enterText(find.byType(TextFormField).at(2), 'password123');
      await tester.enterText(find.byType(TextFormField).at(3), 'different123');
      await tester.ensureVisible(find.widgetWithText(FilledButton, 'Create account'));
      await tester.tap(find.widgetWithText(FilledButton, 'Create account'));
      await tester.pumpAndSettle();

      expect(find.text('Passwords do not match'), findsOneWidget);
    });
  });

  group('HomeScreen, Draft Preservation & Logout Dialog', () {
    testWidgets('preserves unsaved draft across tab switches via IndexedStack and confirms logout', (tester) async {
      final journalRepo = _FakeJournalRepo();
      final insightsRepo = _FakeInsightsRepo();

      await tester.pumpWidget(
        MyApp(
          authProvider: _authedProvider(),
          journalRepository: journalRepo,
          insightsRepository: insightsRepo,
        ),
      );
      await tester.pumpAndSettle();

      // Type a draft in Write tab
      await tester.enterText(find.byType(TextField).at(1), 'My unsaved journal draft');
      await tester.pump();
      expect(find.textContaining('4 words'), findsOneWidget);

      // Switch to Entries tab and back to Write tab
      await tester.tap(find.text('Entries'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Write'));
      await tester.pumpAndSettle();

      // Draft is still intact!
      expect(find.text('My unsaved journal draft'), findsOneWidget);

      // Logout requires confirmation
      await tester.tap(find.byTooltip('Sign out'));
      await tester.pumpAndSettle();
      expect(find.text('Sign out?'), findsOneWidget);
      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();
      expect(find.text('How are you feeling today?'), findsOneWidget);
    });
  });

  group('EntriesList & EntryDetail Flows', () {
    testWidgets('shows ErrorStateView with Retry on API failure then loads and filters entries', (tester) async {
      final repo = _FakeJournalRepo(
        entries: [
          JournalEntry(
            id: 1,
            userId: 1,
            title: 'Morning walk',
            content: 'Felt peaceful and energized today.',
            moodScore: 0.85,
            moodCategory: 'great',
            sentimentLabel: 'joy',
            dominantTopic: 'topic_0_good',
            emotionDistribution: {'joy': 0.88},
            analysisStatus: 'analyzed',
            createdAt: DateTime.utc(2026, 12, 7, 8, 0),
            updatedAt: DateTime.utc(2026, 12, 7, 8, 1),
          ),
          JournalEntry(
            id: 2,
            userId: 1,
            title: 'Late night note',
            content: 'ML timed out on this one.',
            analysisStatus: 'failed',
            createdAt: DateTime.utc(2026, 12, 8, 8, 0),
            updatedAt: DateTime.utc(2026, 12, 8, 8, 1),
          ),
        ],
      )..failList = true;

      await tester.pumpWidget(
        MyApp(
          authProvider: _authedProvider(),
          journalRepository: repo,
          insightsRepository: _FakeInsightsRepo(),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Entries'));
      await tester.pumpAndSettle();

      expect(find.text('Could not load entries'), findsOneWidget);
      expect(find.text('Backend temporarily unavailable'), findsOneWidget);

      // Recover via Retry button
      repo.failList = false;
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();

      expect(find.text('Morning walk'), findsOneWidget);
      expect(find.text('Positivity & Growth'), findsOneWidget);

      // Filter by Failed and open EntryDetail to trigger Retry Analysis
      await tester.tap(find.widgetWithText(ChoiceChip, 'Failed'));
      await tester.pumpAndSettle();
      expect(find.text('Morning walk'), findsNothing);
      expect(find.text('Late night note'), findsOneWidget);

      await tester.tap(find.text('Late night note'));
      await tester.pumpAndSettle();
      expect(find.text('Retry analysis'), findsOneWidget);

      await tester.tap(find.text('Retry analysis'));
      await tester.pumpAndSettle();
      expect(repo.retryCalls, 1);
    });
  });

  group('InsightsScreen Real Chart & Error Resilience', () {
    testWidgets('renders real LineChart from daily insights and human-readable topics', (tester) async {
      final insightsRepo = _FakeInsightsRepo(
        summary: MoodTrends(
          totalEntries: 5,
          averageMood: 0.76,
          moodTrend: 'improving',
          emotionsDistribution: {'joy': 3, 'gratitude': 2},
          topicsDistribution: {'topic_7_time': 0.42},
          periodDays: 30,
        ),
        daily: [
          DailyInsight(date: '2026-12-06', entriesCount: 2, averageMood: 0.65),
          DailyInsight(date: '2026-12-07', entriesCount: 1, averageMood: 0.78),
          DailyInsight(date: '2026-12-08', entriesCount: 2, averageMood: 0.85),
        ],
      );

      await tester.pumpWidget(
        MyApp(
          authProvider: _authedProvider(),
          journalRepository: _FakeJournalRepo(),
          insightsRepository: insightsRepo,
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Insights'));
      await tester.pumpAndSettle();

      expect(find.text('5'), findsOneWidget);
      expect(find.text('76%'), findsOneWidget);
      expect(find.text('Improving'), findsOneWidget);
      expect(find.byType(LineChart), findsOneWidget);
      expect(find.text('Time & Persistence · 42%'), findsOneWidget);
    });

    testWidgets('shows ErrorStateView when insights API fails', (tester) async {
      final insightsRepo = _FakeInsightsRepo()..fail = true;

      await tester.pumpWidget(
        MyApp(
          authProvider: _authedProvider(),
          journalRepository: _FakeJournalRepo(),
          insightsRepository: insightsRepo,
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Insights'));
      await tester.pumpAndSettle();

      expect(find.text('Could not load insights'), findsOneWidget);
      expect(find.text('Insights service error'), findsOneWidget);
    });
  });
}
