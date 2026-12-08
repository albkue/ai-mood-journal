import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/api_error.dart';
import '../services/journal_service.dart';
import '../theme/app_theme.dart';
import '../widgets/state_views.dart';

class JournalEntryScreen extends StatefulWidget {
  final VoidCallback? onEntrySaved;

  const JournalEntryScreen({super.key, this.onEntrySaved});

  @override
  State<JournalEntryScreen> createState() => _JournalEntryScreenState();
}

class _JournalEntryScreenState extends State<JournalEntryScreen> {
  final _titleController = TextEditingController();
  final _contentController = TextEditingController();
  bool _isSaving = false;
  String? _errorMessage;

  static const List<String> _prompts = [
    'What stood out today?',
    'One thing I am grateful for:',
    'What has been on my mind:',
  ];

  @override
  void initState() {
    super.initState();
    _contentController.addListener(_onContentChanged);
  }

  @override
  void dispose() {
    _contentController.removeListener(_onContentChanged);
    _titleController.dispose();
    _contentController.dispose();
    super.dispose();
  }

  void _onContentChanged() {
    if (_errorMessage != null) {
      setState(() => _errorMessage = null);
    } else {
      setState(() {});
    }
  }

  int get _wordCount {
    final trimmed = _contentController.text.trim();
    if (trimmed.isEmpty) return 0;
    return trimmed.split(RegExp(r'\s+')).length;
  }

  void _applyPrompt(String prompt) {
    final current = _contentController.text;
    final updated = current.isEmpty ? '$prompt ' : '$current\n\n$prompt ';
    _contentController.text = updated;
    _contentController.selection = TextSelection.fromPosition(
      TextPosition(offset: updated.length),
    );
  }

  Future<void> _saveEntry() async {
    final content = _contentController.text.trim();
    if (content.isEmpty) {
      setState(() => _errorMessage = 'Please write something before saving.');
      return;
    }

    FocusScope.of(context).unfocus();
    setState(() {
      _isSaving = true;
      _errorMessage = null;
    });

    try {
      final repo = Provider.of<JournalRepository>(context, listen: false);
      await repo.createEntry(
        title: _titleController.text.trim(),
        content: content,
      );

      if (!mounted) return;
      _titleController.clear();
      _contentController.clear();
      widget.onEntrySaved?.call();

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Entry saved. Mood analysis is in progress.'),
          duration: Duration(seconds: 2),
        ),
      );
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() => _errorMessage = e.detail);
    } catch (_) {
      if (!mounted) return;
      setState(
        () => _errorMessage =
            'Could not save entry. Check your connection and try again.',
      );
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;

    return SafeArea(
      top: false,
      child: GestureDetector(
        onTap: () => FocusScope.of(context).unfocus(),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'How are you feeling today?',
                style: textTheme.headlineSmall,
              ),
              const SizedBox(height: 10),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: _prompts.map((prompt) {
                    return Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ActionChip(
                        label: Text(
                          prompt,
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.primary,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                        backgroundColor: AppColors.primarySoft,
                        side: BorderSide.none,
                        onPressed: () => _applyPrompt(prompt),
                      ),
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _titleController,
                textCapitalization: TextCapitalization.sentences,
                textInputAction: TextInputAction.next,
                maxLength: 200,
                decoration: const InputDecoration(
                  hintText: 'Title (optional)',
                  counterText: '',
                ),
              ),
              const SizedBox(height: 12),
              Expanded(
                child: TextField(
                  controller: _contentController,
                  maxLines: null,
                  expands: true,
                  textCapitalization: TextCapitalization.sentences,
                  textAlignVertical: TextAlignVertical.top,
                  style: textTheme.bodyLarge,
                  decoration: const InputDecoration(
                    hintText:
                        'Write about your day, your thoughts, your feelings...',
                    alignLabelWithHint: true,
                  ),
                ),
              ),
              const SizedBox(height: 8),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '$_wordCount ${_wordCount == 1 ? 'word' : 'words'} · ${_contentController.text.length} chars',
                    style: textTheme.bodySmall,
                  ),
                  if (_contentController.text.isNotEmpty)
                    TextButton(
                      onPressed: _isSaving
                          ? null
                          : () {
                              _titleController.clear();
                              _contentController.clear();
                            },
                      child: const Text('Clear'),
                    ),
                ],
              ),
              if (_errorMessage != null) ...[
                const SizedBox(height: 8),
                InlineErrorBanner(
                  message: _errorMessage!,
                  onDismiss: () => setState(() => _errorMessage = null),
                ),
              ],
              const SizedBox(height: 10),
              FilledButton.icon(
                onPressed: _isSaving ? null : _saveEntry,
                icon: _isSaving
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: AppColors.onPrimary,
                        ),
                      )
                    : const Icon(Icons.check, size: 18),
                label: Text(_isSaving ? 'Saving...' : 'Save entry'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
