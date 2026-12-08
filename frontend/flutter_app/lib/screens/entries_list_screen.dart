import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/api_error.dart';
import '../core/topic_labels.dart';
import '../models/journal_entry.dart';
import '../services/journal_service.dart';
import '../theme/app_theme.dart';
import '../widgets/state_views.dart';
import 'entry_detail_screen.dart';

class EntriesListScreen extends StatefulWidget {
  final ValueNotifier<int>? refreshTrigger;

  const EntriesListScreen({super.key, this.refreshTrigger});

  @override
  State<EntriesListScreen> createState() => _EntriesListScreenState();
}

class _EntriesListScreenState extends State<EntriesListScreen> {
  final TextEditingController _searchController = TextEditingController();
  List<JournalEntry> _entries = const [];
  bool _isLoading = true;
  String? _error;
  String _statusFilter = 'all';

  @override
  void initState() {
    super.initState();
    widget.refreshTrigger?.addListener(_loadEntries);
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadEntries());
  }

  @override
  void dispose() {
    widget.refreshTrigger?.removeListener(_loadEntries);
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadEntries() async {
    if (!mounted) return;
    setState(() {
      if (_entries.isEmpty) _isLoading = true;
      _error = null;
    });

    try {
      final repo = Provider.of<JournalRepository>(context, listen: false);
      final data = await repo.listEntries();
      if (!mounted) return;
      setState(() {
        _entries = data;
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
        _error = 'Unable to load your entries. Check your connection and try again.';
        _isLoading = false;
      });
    }
  }

  List<JournalEntry> get _filteredEntries {
    final query = _searchController.text.trim().toLowerCase();
    return _entries.where((entry) {
      if (_statusFilter != 'all' && entry.analysisStatus != _statusFilter) {
        return false;
      }
      if (query.isEmpty) return true;
      return entry.title.toLowerCase().contains(query) ||
          entry.content.toLowerCase().contains(query) ||
          (entry.sentimentLabel?.toLowerCase().contains(query) ?? false);
    }).toList();
  }

  String _formatDate(DateTime date) {
    final local = date.toLocal();
    const months = [
      'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    ];
    return '${months[local.month - 1]} ${local.day}, ${local.year}';
  }

  Future<void> _openEntry(JournalEntry entry) async {
    await Navigator.of(context).push<bool>(
      MaterialPageRoute(builder: (_) => EntryDetailScreen(entry: entry)),
    );
    if (mounted) {
      await _loadEntries();
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return Center(
        child: Semantics(
          label: 'Loading journal entries',
          child: const CircularProgressIndicator(),
        ),
      );
    }

    if (_error != null && _entries.isEmpty) {
      return ErrorStateView(
        title: 'Could not load entries',
        message: _error!,
        onRetry: _loadEntries,
      );
    }

    if (_entries.isEmpty) {
      return EmptyStateView(
        icon: Icons.auto_stories_outlined,
        title: 'No entries yet',
        subtitle:
            'Your reflections will appear here once you write your first journal entry.',
        actionLabel: 'Refresh',
        onAction: _loadEntries,
      );
    }

    final filtered = _filteredEntries;

    return RefreshIndicator(
      onRefresh: _loadEntries,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: Column(
              children: [
                if (_error != null) ...[
                  InlineErrorBanner(
                    message: _error!,
                    onDismiss: () => setState(() => _error = null),
                  ),
                  const SizedBox(height: 10),
                ],
                TextField(
                  controller: _searchController,
                  onChanged: (_) => setState(() {}),
                  textInputAction: TextInputAction.search,
                  decoration: InputDecoration(
                    hintText: 'Search entries or emotions...',
                    prefixIcon: const Icon(Icons.search),
                    suffixIcon: _searchController.text.isNotEmpty
                        ? IconButton(
                            onPressed: () {
                              _searchController.clear();
                              setState(() {});
                            },
                            icon: const Icon(Icons.close),
                            tooltip: 'Clear search',
                          )
                        : null,
                  ),
                ),
                const SizedBox(height: 10),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _buildFilterChip('all', 'All (${_entries.length})'),
                      const SizedBox(width: 8),
                      _buildFilterChip('analyzed', 'Analyzed'),
                      const SizedBox(width: 8),
                      _buildFilterChip('pending', 'Pending'),
                      const SizedBox(width: 8),
                      _buildFilterChip('failed', 'Failed'),
                    ],
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: filtered.isEmpty
                ? EmptyStateView(
                    icon: Icons.filter_list_off,
                    title: 'No matching entries',
                    subtitle: 'Try clearing your search or status filter.',
                    actionLabel: 'Clear filters',
                    onAction: () {
                      _searchController.clear();
                      setState(() => _statusFilter = 'all');
                    },
                  )
                : ListView.separated(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                    itemCount: filtered.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 12),
                    itemBuilder: (context, index) {
                      return _buildEntryCard(context, filtered[index]);
                    },
                  ),
          ),
        ],
      ),
    );
  }

  Widget _buildFilterChip(String value, String label) {
    final selected = _statusFilter == value;
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) => setState(() => _statusFilter = value),
      selectedColor: AppColors.primarySoft,
      labelStyle: TextStyle(
        color: selected ? AppColors.primary : AppColors.inkSecondary,
        fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
        fontSize: 13,
      ),
      side: BorderSide(
        color: selected ? AppColors.primary : AppColors.border,
      ),
    );
  }

  Widget _buildEntryCard(BuildContext context, JournalEntry entry) {
    final textTheme = Theme.of(context).textTheme;
    final title = entry.title.isEmpty ? 'Untitled entry' : entry.title;
    final preview = entry.content.length > 130
        ? '${entry.content.substring(0, 130)}...'
        : entry.content;

    final topEmotions = entry.emotionDistribution == null
        ? const <MapEntry<String, double>>[]
        : (entry.emotionDistribution!.entries.toList()
              ..sort((a, b) => b.value.compareTo(a.value)))
            .take(2)
            .toList();

    return Semantics(
      button: true,
      label:
          '$title, ${_formatDate(entry.createdAt)}, status ${entry.analysisStatus}. Double tap to open.',
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => _openEntry(entry),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            title,
                            style: textTheme.titleMedium,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          Text(
                            _formatDate(entry.createdAt),
                            style: textTheme.bodySmall,
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    StatusBadge(status: entry.analysisStatus),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  preview,
                  style: textTheme.bodyMedium,
                  maxLines: 3,
                  overflow: TextOverflow.ellipsis,
                ),
                if (entry.moodScore != null ||
                    topEmotions.isNotEmpty ||
                    entry.dominantTopic != null) ...[
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      if (entry.moodScore != null)
                        EditorialTag(
                          label:
                              '${TopicLabels.formatMoodCategory(entry.moodCategory, entry.moodScore)} · ${entry.moodScore!.toStringAsFixed(1)}',
                          backgroundColor: entry.moodScore! >= 0.5
                              ? AppColors.successBg
                              : AppColors.warningBg,
                          foregroundColor: entry.moodScore! >= 0.5
                              ? AppColors.successFg
                              : AppColors.warningFg,
                          icon: Icons.mood_outlined,
                          semanticsLabel:
                              'Mood ${TopicLabels.formatMoodCategory(entry.moodCategory, entry.moodScore)}, score ${entry.moodScore!.toStringAsFixed(1)}',
                        ),
                      for (final e in topEmotions)
                        EditorialTag(
                          label:
                              '${TopicLabels.formatEmotion(e.key)} ${(e.value * 100).toStringAsFixed(0)}%',
                          backgroundColor: AppColors.emotionBg,
                          foregroundColor: AppColors.emotionFg,
                        ),
                      if (entry.dominantTopic != null)
                        EditorialTag(
                          label: TopicLabels.formatTopic(entry.dominantTopic!),
                          backgroundColor: AppColors.infoBg,
                          foregroundColor: AppColors.infoFg,
                        ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
