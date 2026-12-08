import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/api_error.dart';
import '../core/topic_labels.dart';
import '../models/journal_entry.dart';
import '../services/journal_service.dart';
import '../theme/app_theme.dart';
import '../widgets/state_views.dart';

/// Full entry detail screen supporting reading, editing, deletion, and retrying failed analysis.
class EntryDetailScreen extends StatefulWidget {
  final JournalEntry entry;

  const EntryDetailScreen({super.key, required this.entry});

  @override
  State<EntryDetailScreen> createState() => _EntryDetailScreenState();
}

class _EntryDetailScreenState extends State<EntryDetailScreen> {
  late JournalEntry _entry;
  bool _isEditing = false;
  bool _isBusy = false;
  String? _error;

  late final TextEditingController _titleController;
  late final TextEditingController _contentController;

  @override
  void initState() {
    super.initState();
    _entry = widget.entry;
    _titleController = TextEditingController(text: _entry.title);
    _contentController = TextEditingController(text: _entry.content);
  }

  @override
  void dispose() {
    _titleController.dispose();
    _contentController.dispose();
    super.dispose();
  }

  String _formatDate(DateTime date) {
    final local = date.toLocal();
    const months = [
      'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    ];
    final hh = local.hour.toString().padLeft(2, '0');
    final mm = local.minute.toString().padLeft(2, '0');
    return '${months[local.month - 1]} ${local.day}, ${local.year} · $hh:$mm';
  }

  Future<void> _saveEdit() async {
    final content = _contentController.text.trim();
    if (content.isEmpty) {
      setState(() => _error = 'Entry content cannot be empty.');
      return;
    }

    setState(() {
      _isBusy = true;
      _error = null;
    });

    try {
      final repo = Provider.of<JournalRepository>(context, listen: false);
      final updated = await repo.updateEntry(
        id: _entry.id,
        title: _titleController.text.trim(),
        content: content,
      );
      if (!mounted) return;
      setState(() {
        _entry = updated;
        _isEditing = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Entry updated.')),
      );
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() => _error = e.detail);
    } catch (_) {
      if (!mounted) return;
      setState(() => _error = 'Failed to update entry. Please try again.');
    } finally {
      if (mounted) setState(() => _isBusy = false);
    }
  }

  Future<void> _retryAnalysis() async {
    setState(() {
      _isBusy = true;
      _error = null;
    });

    try {
      final repo = Provider.of<JournalRepository>(context, listen: false);
      await repo.retryAnalysis(_entry.id);
      if (!mounted) return;
      setState(() {
        _entry = JournalEntry(
          id: _entry.id,
          userId: _entry.userId,
          title: _entry.title,
          content: _entry.content,
          analysisStatus: 'pending',
          createdAt: _entry.createdAt,
          updatedAt: DateTime.now(),
        );
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Analysis retry scheduled.')),
      );
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() => _error = e.detail);
    } catch (_) {
      if (!mounted) return;
      setState(() => _error = 'Could not schedule retry. Please try again.');
    } finally {
      if (mounted) setState(() => _isBusy = false);
    }
  }

  Future<void> _confirmDelete() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete entry?'),
        content: const Text(
          'This journal entry and its mood analysis will be permanently deleted.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.errorFg,
              foregroundColor: Colors.white,
            ),
            child: const Text('Delete'),
          ),
        ],
      ),
    );

    if (confirmed != true || !mounted) return;

    setState(() {
      _isBusy = true;
      _error = null;
    });

    try {
      final repo = Provider.of<JournalRepository>(context, listen: false);
      await repo.deleteEntry(_entry.id);
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.detail;
        _isBusy = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Failed to delete entry. Please try again.';
        _isBusy = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return PopScope(
      canPop: !_isBusy,
      child: Scaffold(
        appBar: AppBar(
          title: Text(_isEditing ? 'Edit entry' : 'Entry'),
          bottom: const PreferredSize(
            preferredSize: Size.fromHeight(1),
            child: Divider(height: 1),
          ),
          actions: [
            if (!_isEditing) ...[
              IconButton(
                onPressed: _isBusy ? null : () => setState(() => _isEditing = true),
                icon: const Icon(Icons.edit_outlined),
                tooltip: 'Edit entry',
              ),
              IconButton(
                onPressed: _isBusy ? null : _confirmDelete,
                icon: const Icon(Icons.delete_outline),
                tooltip: 'Delete entry',
              ),
            ] else
              TextButton(
                onPressed: _isBusy
                    ? null
                    : () {
                        _titleController.text = _entry.title;
                        _contentController.text = _entry.content;
                        setState(() {
                          _isEditing = false;
                          _error = null;
                        });
                      },
                child: const Text('Cancel'),
              ),
          ],
        ),
        body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_error != null) ...[
                  InlineErrorBanner(
                    message: _error!,
                    onDismiss: () => setState(() => _error = null),
                  ),
                  const SizedBox(height: 16),
                ],
                if (_isEditing) ...[
                  TextField(
                    controller: _titleController,
                    textCapitalization: TextCapitalization.sentences,
                    decoration: const InputDecoration(labelText: 'Title'),
                  ),
                  const SizedBox(height: 14),
                  TextField(
                    controller: _contentController,
                    maxLines: 10,
                    minLines: 6,
                    textCapitalization: TextCapitalization.sentences,
                    style: textTheme.bodyLarge,
                    decoration: const InputDecoration(
                      labelText: 'Content',
                      alignLabelWithHint: true,
                    ),
                  ),
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _isBusy ? null : _saveEdit,
                    child: _isBusy
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: AppColors.onPrimary,
                            ),
                          )
                        : const Text('Save changes'),
                  ),
                ] else ...[
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          _formatDate(_entry.createdAt),
                          style: textTheme.bodySmall,
                        ),
                      ),
                      StatusBadge(status: _entry.analysisStatus),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(
                    _entry.title.isEmpty ? 'Untitled entry' : _entry.title,
                    style: textTheme.headlineSmall,
                  ),
                  const SizedBox(height: 16),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(18),
                      child: SelectableText(
                        _entry.content,
                        style: textTheme.bodyLarge,
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  if (_entry.analysisStatus == 'failed') ...[
                    Card(
                      color: AppColors.errorBg,
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Analysis failed',
                              style: textTheme.titleSmall?.copyWith(
                                color: AppColors.errorFg,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Mood analysis could not complete for this entry. You can queue a retry now.',
                              style: textTheme.bodySmall?.copyWith(
                                color: AppColors.errorFg,
                              ),
                            ),
                            const SizedBox(height: 12),
                            FilledButton.icon(
                              onPressed: _isBusy ? null : _retryAnalysis,
                              icon: const Icon(Icons.refresh, size: 18),
                              label: const Text('Retry analysis'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ] else if (_entry.analysisStatus == 'analyzed') ...[
                    Text('Mood Analysis', style: textTheme.titleMedium),
                    const SizedBox(height: 10),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (_entry.moodScore != null)
                                  EditorialTag(
                                    label:
                                        '${TopicLabels.formatMoodCategory(_entry.moodCategory, _entry.moodScore)} (${_entry.moodScore!.toStringAsFixed(2)})',
                                    backgroundColor: _entry.moodScore! >= 0.5
                                        ? AppColors.successBg
                                        : AppColors.warningBg,
                                    foregroundColor: _entry.moodScore! >= 0.5
                                        ? AppColors.successFg
                                        : AppColors.warningFg,
                                    icon: Icons.mood_outlined,
                                    semanticsLabel:
                                        'Mood score ${_entry.moodScore!.toStringAsFixed(2)}, ${TopicLabels.formatMoodCategory(_entry.moodCategory, _entry.moodScore)}',
                                  ),
                                if (_entry.dominantTopic != null)
                                  EditorialTag(
                                    label: TopicLabels.formatTopic(
                                      _entry.dominantTopic!,
                                    ),
                                    backgroundColor: AppColors.infoBg,
                                    foregroundColor: AppColors.infoFg,
                                    icon: Icons.tag,
                                  ),
                              ],
                            ),
                            if (_entry.emotionDistribution != null &&
                                _entry.emotionDistribution!.isNotEmpty) ...[
                              const SizedBox(height: 14),
                              Text('Emotions', style: textTheme.labelMedium),
                              const SizedBox(height: 8),
                              Wrap(
                                spacing: 6,
                                runSpacing: 6,
                                children: (_entry.emotionDistribution!.entries
                                        .toList()
                                      ..sort((a, b) => b.value.compareTo(a.value)))
                                    .take(5)
                                    .map((e) {
                                  final pct = (e.value * 100).toStringAsFixed(0);
                                  return EditorialTag(
                                    label:
                                        '${TopicLabels.formatEmotion(e.key)} $pct%',
                                    backgroundColor: AppColors.emotionBg,
                                    foregroundColor: AppColors.emotionFg,
                                  );
                                }).toList(),
                              ),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ],
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
