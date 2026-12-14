import 'dart:math';
import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/question_card.dart';

enum PracticeSource { all, wrong, bookmark }

class PracticeScreen extends StatefulWidget {
  final List<JlptQuestion> questions;
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final JlptLevel? initialLevel;
  final PracticeSource initialSource;
  final int navVersion;
  final void Function(JlptQuestion, bool) onAnswer;
  final ValueChanged<String> onToggleBookmark;
  final ValueChanged<String> onRemoveWrong;

  const PracticeScreen({
    super.key,
    required this.questions,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.initialLevel,
    required this.initialSource,
    required this.navVersion,
    required this.onAnswer,
    required this.onToggleBookmark,
    required this.onRemoveWrong,
  });

  @override
  State<PracticeScreen> createState() => _PracticeScreenState();
}

class _PracticeScreenState extends State<PracticeScreen> {
  JlptLevel? _level;
  QuestionCategory? _category;
  QuestionSubtype? _subtype;
  PracticeSource _source = PracticeSource.all;
  bool _listeningMode = false;
  int _shuffleSeed = 0;
  int _index = 0;
  final Map<String, int> _answers = {};

  @override
  void initState() {
    super.initState();
    _level = widget.initialLevel;
    _source = widget.initialSource;
  }

  @override
  void didUpdateWidget(covariant PracticeScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.navVersion != widget.navVersion) {
      _level = widget.initialLevel;
      _source = widget.initialSource;
      _index = 0;
    }
  }

  List<JlptQuestion> get _filtered {
    final list = widget.questions.where((q) {
      if (_level != null && q.level != _level) return false;
      if (_category != null && q.category != _category) return false;
      if (_subtype != null && q.subtype != _subtype) return false;
      if (_source == PracticeSource.wrong && !widget.stats.wrongIds.contains(q.id)) {
        return false;
      }
      if (_source == PracticeSource.bookmark &&
          !widget.stats.bookmarkIds.contains(q.id)) {
        return false;
      }
      return true;
    }).toList();

    if (_shuffleSeed > 0) {
      list.shuffle(Random(_shuffleSeed));
    }
    return list;
  }

  void _maybeAutoSpeakPrompt(JlptQuestion q) {
    if (widget.settings.autoSpeakPrompt) {
      widget.tts.speak(q.audioText, rate: widget.settings.speechRate);
    }
  }

  @override
  Widget build(BuildContext context) {
    final list = _filtered;
    final safeIdx = list.isEmpty ? 0 : _index.clamp(0, list.length - 1);
    final current = list.isEmpty ? null : list[safeIdx];
    final selected = current == null ? null : _answers[current.id];

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // Filter Card
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _FilterPill(
                        label: '全部級別',
                        selected: _level == null,
                        onTap: () => setState(() {
                          _level = null;
                          _index = 0;
                        }),
                      ),
                      ...JlptLevel.values.map(
                        (lvl) => _FilterPill(
                          label: lvl.code,
                          selected: _level == lvl,
                          onTap: () => setState(() {
                            _level = lvl;
                            _index = 0;
                          }),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 8),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _FilterPill(
                        label: '全科目',
                        selected: _category == null,
                        onTap: () => setState(() {
                          _category = null;
                          _index = 0;
                        }),
                      ),
                      ...QuestionCategory.values.map(
                        (cat) => _FilterPill(
                          label: cat.label,
                          selected: _category == cat,
                          onTap: () => setState(() {
                            _category = cat;
                            _index = 0;
                          }),
                        ),
                      ),
                      const SizedBox(width: 8),
                      _FilterPill(
                        label: '錯題(${widget.stats.wrongIds.length})',
                        selected: _source == PracticeSource.wrong,
                        onTap: () => setState(() {
                          _source = _source == PracticeSource.wrong
                              ? PracticeSource.all
                              : PracticeSource.wrong;
                          _index = 0;
                        }),
                      ),
                      _FilterPill(
                        label: '收藏(${widget.stats.bookmarkIds.length})',
                        selected: _source == PracticeSource.bookmark,
                        onTap: () => setState(() {
                          _source = _source == PracticeSource.bookmark
                              ? PracticeSource.all
                              : PracticeSource.bookmark;
                          _index = 0;
                        }),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 8),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _FilterPill(
                        label: '全細項',
                        selected: _subtype == null,
                        onTap: () => setState(() {
                          _subtype = null;
                          _index = 0;
                        }),
                      ),
                      ...QuestionSubtype.values
                          .where((s) => s != QuestionSubtype.listeningComprehension)
                          .map(
                            (sub) => _FilterPill(
                              label: sub.label,
                              selected: _subtype == sub,
                              onTap: () => setState(() {
                                _subtype = sub;
                                _index = 0;
                              }),
                            ),
                          ),
                    ],
                  ),
                ),
                const Divider(height: 20),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilterChip(
                      avatar: const Icon(Icons.headphones, size: 16),
                      label: const Text('聽解模式', style: TextStyle(fontSize: 12)),
                      selected: _listeningMode,
                      onSelected: (v) => setState(() => _listeningMode = v),
                    ),
                    ActionChip(
                      avatar: const Icon(Icons.shuffle, size: 16),
                      label: const Text('洗牌重練', style: TextStyle(fontSize: 12)),
                      onPressed: () => setState(() {
                        _shuffleSeed++;
                        _answers.clear();
                        _index = 0;
                      }),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),

        if (current == null)
          const Card(
            child: Padding(
              padding: EdgeInsets.all(32),
              child: Center(child: Text('目前篩選條件下沒有題目，請調整篩選條件。')),
            ),
          )
        else ...[
          QuestionCard(
            question: current,
            selectedIndex: selected,
            showResult: selected != null,
            showFurigana: widget.settings.showFurigana,
            isBookmarked: widget.stats.bookmarkIds.contains(current.id),
            onToggleBookmark: () => widget.onToggleBookmark(current.id),
            tts: widget.tts,
            speechRate: widget.settings.speechRate,
            listeningMode: _listeningMode,
            showOptionAudio: widget.settings.showOptionAudio,
            questionNumber: safeIdx + 1,
            totalQuestions: list.length,
            wrongStreak: widget.stats.wrongIds.contains(current.id)
                ? (widget.stats.wrongStreaks[current.id] ?? 0)
                : null,
            onSelect: (optIdx) {
              if (_answers.containsKey(current.id)) return;
              setState(() => _answers[current.id] = optIdx);
              final isCorrect = optIdx == current.answerIndex;
              widget.onAnswer(current, isCorrect);
              if (widget.settings.autoSpeakAnswer) {
                final ans = current.options[current.answerIndex];
                widget.tts.speak(
                  TtsService.containsJapanese(ans) ? ans : current.audioText,
                  rate: widget.settings.speechRate,
                );
              }
            },
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              OutlinedButton.icon(
                onPressed: safeIdx > 0
                    ? () {
                        setState(() => _index = safeIdx - 1);
                        _maybeAutoSpeakPrompt(list[safeIdx - 1]);
                      }
                    : null,
                icon: const Icon(Icons.chevron_left),
                label: const Text('上一題'),
              ),
              if (selected != null &&
                  selected == current.answerIndex &&
                  widget.stats.wrongIds.contains(current.id))
                TextButton.icon(
                  onPressed: () => widget.onRemoveWrong(current.id),
                  icon: const Icon(Icons.delete_outline, color: WashiColors.matcha),
                  label: const Text(
                    '移出錯題本',
                    style: TextStyle(color: WashiColors.matcha),
                  ),
                ),
              FilledButton.icon(
                onPressed: safeIdx < list.length - 1
                    ? () {
                        setState(() => _index = safeIdx + 1);
                        _maybeAutoSpeakPrompt(list[safeIdx + 1]);
                      }
                    : null,
                icon: const Icon(Icons.chevron_right),
                label: const Text('下一題'),
              ),
            ],
          ),
        ],
      ],
    );
  }
}

class _FilterPill extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _FilterPill({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(right: 6),
      child: ChoiceChip(
        label: Text(label, style: const TextStyle(fontSize: 12)),
        selected: selected,
        onSelected: (_) => onTap(),
        visualDensity: VisualDensity.compact,
      ),
    );
  }
}
