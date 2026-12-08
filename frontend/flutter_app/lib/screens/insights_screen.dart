import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/api_error.dart';
import '../core/topic_labels.dart';
import '../models/insights.dart';
import '../services/insights_service.dart';
import '../theme/app_theme.dart';
import '../widgets/state_views.dart';

class InsightsScreen extends StatefulWidget {
  final ValueNotifier<int>? refreshTrigger;

  const InsightsScreen({super.key, this.refreshTrigger});

  @override
  State<InsightsScreen> createState() => _InsightsScreenState();
}

class _InsightsScreenState extends State<InsightsScreen> {
  MoodTrends? _summary;
  List<DailyInsight> _dailyInsights = const [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    widget.refreshTrigger?.addListener(_loadAll);
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadAll());
  }

  @override
  void dispose() {
    widget.refreshTrigger?.removeListener(_loadAll);
    super.dispose();
  }

  Future<void> _loadAll() async {
    if (!mounted) return;
    setState(() {
      if (_summary == null) _isLoading = true;
      _error = null;
    });

    try {
      final repo = Provider.of<InsightsRepository>(context, listen: false);
      final results = await Future.wait<dynamic>([
        repo.getSummary(days: 30),
        repo.getDailyInsights(),
      ]);
      if (!mounted) return;
      final summary = results[0] as MoodTrends;
      final daily = (results[1] as List<DailyInsight>)
        ..sort((a, b) => a.date.compareTo(b.date));
      setState(() {
        _summary = summary;
        _dailyInsights = daily;
        _isLoading = false;
      });
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.detail;
        _isLoading = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Unable to load insights. Check your connection and try again.';
        _isLoading = false;
      });
    }
  }

  String _shortDate(String isoDate) {
    final parts = isoDate.split('-');
    if (parts.length == 3) {
      return '${parts[1]}/${parts[2]}';
    }
    return isoDate;
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return Center(
        child: Semantics(
          label: 'Loading mood insights',
          child: const CircularProgressIndicator(),
        ),
      );
    }

    if (_error != null && _summary == null) {
      return ErrorStateView(
        title: 'Could not load insights',
        message: _error!,
        onRetry: _loadAll,
      );
    }

    final summary = _summary ?? MoodTrends();
    final textTheme = Theme.of(context).textTheme;

    if (summary.totalEntries == 0) {
      return RefreshIndicator(
        onRefresh: _loadAll,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            const SizedBox(height: 60),
            EmptyStateView(
              icon: Icons.insights_outlined,
              title: 'No insights yet',
              subtitle:
                  'Write and analyze a few journal entries to see your mood patterns and themes.',
              actionLabel: 'Refresh',
              onAction: _loadAll,
            ),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadAll,
      child: SingleChildScrollView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (_error != null) ...[
              InlineErrorBanner(
                message: _error!,
                onDismiss: () => setState(() => _error = null),
              ),
              const SizedBox(height: 12),
            ],
            Text(
              'Last ${summary.periodDays} days',
              style: textTheme.labelMedium,
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: _buildStatCard(
                    context,
                    label: 'Entries',
                    value: '${summary.totalEntries}',
                    icon: Icons.auto_stories_outlined,
                    bg: AppColors.primarySoft,
                    fg: AppColors.primary,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _buildStatCard(
                    context,
                    label: 'Avg Mood',
                    value: summary.averageMood > 0
                        ? '${(summary.averageMood * 100).round()}%'
                        : '—',
                    icon: Icons.mood_outlined,
                    bg: AppColors.successBg,
                    fg: AppColors.successFg,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            _buildStatCard(
              context,
              label: 'Mood Trend',
              value: TopicLabels.formatMoodTrend(summary.moodTrend),
              icon: Icons.trending_up,
              bg: AppColors.infoBg,
              fg: AppColors.infoFg,
            ),
            const SizedBox(height: 24),
            Text('Mood Over Time', style: textTheme.titleLarge),
            const SizedBox(height: 10),
            Card(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(12, 18, 18, 12),
                child: _buildMoodChartSection(context),
              ),
            ),
            if (summary.emotionsDistribution.isNotEmpty) ...[
              const SizedBox(height: 24),
              Text('Top Emotions', style: textTheme.titleLarge),
              const SizedBox(height: 10),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: (summary.emotionsDistribution.entries.toList()
                          ..sort((a, b) => b.value.compareTo(a.value)))
                        .map((e) {
                      return EditorialTag(
                        label: '${TopicLabels.formatEmotion(e.key)} · ${e.value}',
                        backgroundColor: AppColors.emotionBg,
                        foregroundColor: AppColors.emotionFg,
                      );
                    }).toList(),
                  ),
                ),
              ),
            ],
            if (summary.topicsDistribution.isNotEmpty) ...[
              const SizedBox(height: 24),
              Text('Recurring Themes', style: textTheme.titleLarge),
              const SizedBox(height: 10),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: (summary.topicsDistribution.entries.toList()
                          ..sort((a, b) => b.value.compareTo(a.value)))
                        .take(6)
                        .map((e) {
                      return EditorialTag(
                        label:
                            '${TopicLabels.formatTopic(e.key)} · ${(e.value * 100).round()}%',
                        backgroundColor: AppColors.infoBg,
                        foregroundColor: AppColors.infoFg,
                      );
                    }).toList(),
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildStatCard(
    BuildContext context, {
    required String label,
    required String value,
    required IconData icon,
    required Color bg,
    required Color fg,
  }) {
    final textTheme = Theme.of(context).textTheme;
    return Semantics(
      label: '$label: $value',
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: bg,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Icon(icon, color: fg, size: 22),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(label, style: textTheme.bodySmall),
                    const SizedBox(height: 2),
                    Text(
                      value,
                      style: textTheme.titleLarge,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMoodChartSection(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    if (_dailyInsights.length < 2) {
      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 8),
        child: Column(
          children: [
            const Icon(Icons.show_chart, size: 28, color: AppColors.inkSecondary),
            const SizedBox(height: 8),
            Text(
              _dailyInsights.isEmpty
                  ? 'Daily mood points will appear once entries are analyzed.'
                  : 'Write on at least 2 days to chart your mood trend over time.',
              style: textTheme.bodyMedium?.copyWith(color: AppColors.inkSecondary),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      );
    }

    final spots = <FlSpot>[
      for (int i = 0; i < _dailyInsights.length; i++)
        FlSpot(i.toDouble(), _dailyInsights[i].averageMood.clamp(0.0, 1.0)),
    ];

    final step = (_dailyInsights.length / 4).ceil().clamp(1, _dailyInsights.length);

    return Semantics(
      label:
          'Daily mood chart across ${_dailyInsights.length} days, latest mood ${(_dailyInsights.last.averageMood * 100).round()} percent',
      child: SizedBox(
        height: 210,
        child: LineChart(
          LineChartData(
            minY: 0,
            maxY: 1,
            gridData: FlGridData(
              show: true,
              drawVerticalLine: false,
              horizontalInterval: 0.25,
              getDrawingHorizontalLine: (_) => const FlLine(
                color: AppColors.border,
                strokeWidth: 1,
                dashArray: [4, 4],
              ),
            ),
            borderData: FlBorderData(show: false),
            titlesData: FlTitlesData(
              topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
              rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
              leftTitles: AxisTitles(
                sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 36,
                  interval: 0.5,
                  getTitlesWidget: (value, _) {
                    return Text(
                      '${(value * 100).round()}%',
                      style: const TextStyle(
                        fontSize: 11,
                        color: AppColors.inkSecondary,
                      ),
                    );
                  },
                ),
              ),
              bottomTitles: AxisTitles(
                sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 26,
                  interval: step.toDouble(),
                  getTitlesWidget: (value, _) {
                    final idx = value.toInt();
                    if (idx < 0 || idx >= _dailyInsights.length) {
                      return const SizedBox.shrink();
                    }
                    return Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text(
                        _shortDate(_dailyInsights[idx].date),
                        style: const TextStyle(
                          fontSize: 11,
                          color: AppColors.inkSecondary,
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
            lineTouchData: LineTouchData(
              handleBuiltInTouches: true,
              touchTooltipData: LineTouchTooltipData(
                tooltipBgColor: AppColors.ink,
                getTooltipItems: (touchedSpots) {
                  return touchedSpots.map((spot) {
                    final idx = spot.x.toInt().clamp(0, _dailyInsights.length - 1);
                    final day = _dailyInsights[idx];
                    return LineTooltipItem(
                      '${day.date}\nMood: ${(day.averageMood * 100).round()}% (${day.entriesCount})',
                      const TextStyle(
                        color: Colors.white,
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                      ),
                    );
                  }).toList();
                },
              ),
            ),
            lineBarsData: [
              LineChartBarData(
                spots: spots,
                isCurved: true,
                preventCurveOverShooting: true,
                color: AppColors.primary,
                barWidth: 2.5,
                dotData: const FlDotData(show: true),
                belowBarData: BarAreaData(
                  show: true,
                  color: AppColors.primary.withValues(alpha: 0.08),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
