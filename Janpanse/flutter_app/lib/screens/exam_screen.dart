import 'dart:async';
import 'dart:math';
import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/question_card.dart';

class ExamScreen extends StatefulWidget {
  final List<JlptQuestion> questions;
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final void Function(JlptQuestion, bool) onAnswer;
  final ValueChanged<String> onToggleBookmark;

  const ExamScreen({
    super.key,
    required this.questions,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.onAnswer,
    required this.onToggleBookmark,
  });

  @override
  State<ExamScreen> createState() => _ExamScreenState();
}

enum _ExamPhase { setup, running, result }

class _ExamScreenState extends State<ExamScreen> {
  _ExamPhase _phase = _ExamPhase.setup;
  final Set<JlptLevel> _levels = {...JlptLevel.values};
  final Set<QuestionCategory> _cats = {...QuestionCategory.values};
  int _count = 10;
  int _minutes = 10;

  List<JlptQuestion> _examQuestions = [];
  List<int?> _userAnswers = [];
  int _currentIdx = 0;
  int _remainingSeconds = 0;
  Timer? _timer;

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  List<JlptQuestion> get _pool => widget.questions
      .where((q) => _levels.contains(q.level) && _cats.contains(q.category))
      .toList();

  void _startExam() {
    final pool = _pool..shuffle(Random());
    if (pool.isEmpty) return;
    final picked = pool.take(_count).toList();
    setState(() {
      _examQuestions = picked;
      _userAnswers = List<int?>.filled(picked.length, null);
      _currentIdx = 0;
      _remainingSeconds = _minutes * 60;
      _phase = _ExamPhase.running;
    });
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) return;
      if (_remainingSeconds <= 1) {
        t.cancel();
        _finishExam();
      } else {
        setState(() => _remainingSeconds--);
      }
    });
  }

  void _finishExam() {
    _timer?.cancel();
    for (var i = 0; i < _examQuestions.length; i++) {
      final q = _examQuestions[i];
      widget.onAnswer(q, _userAnswers[i] == q.answerIndex);
    }
    setState(() => _phase = _ExamPhase.result);
  }

  String _formatTime(int sec) {
    final m = (sec ~/ 60).toString().padLeft(2, '0');
    final s = (sec % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  @override
  Widget build(BuildContext context) {
    if (_phase == _ExamPhase.setup) {
      final poolCount = _pool.length;
      return ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    '設定模擬測驗',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 6),
                  const Text(
                    '測驗期間隱藏解析並啟動倒數，交卷後採 JLPT 180 分換算制與分科門檻評分。',
                    style: TextStyle(fontSize: 12),
                  ),
                  const SizedBox(height: 18),
                  const Text('級別', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    children: JlptLevel.values.map((lvl) {
                      return FilterChip(
                        label: Text(lvl.code),
                        selected: _levels.contains(lvl),
                        onSelected: (v) => setState(() {
                          if (v) {
                            _levels.add(lvl);
                          } else {
                            _levels.remove(lvl);
                          }
                        }),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  const Text('科目', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    children: QuestionCategory.values.map((cat) {
                      return FilterChip(
                        label: Text(cat.label),
                        selected: _cats.contains(cat),
                        onSelected: (v) => setState(() {
                          if (v) {
                            _cats.add(cat);
                          } else {
                            _cats.remove(cat);
                          }
                        }),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  Text('題數（符合題庫：$poolCount 題）',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    children: [5, 10, 15, 25].map((c) {
                      return ChoiceChip(
                        label: Text('$c 題'),
                        selected: _count == c,
                        onSelected: (_) => setState(() => _count = c),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  const Text('限時', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    children: [5, 10, 15, 25].map((m) {
                      return ChoiceChip(
                        label: Text('$m 分鐘'),
                        selected: _minutes == m,
                        onSelected: (_) => setState(() => _minutes = m),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 20),
                  if (poolCount == 0)
                    const Padding(
                      padding: EdgeInsets.only(bottom: 10),
                      child: Text(
                        '請至少選擇一個級別與一個科目。',
                        style: TextStyle(color: WashiColors.shu, fontSize: 12),
                      ),
                    ),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton.icon(
                      onPressed: poolCount == 0 ? null : _startExam,
                      icon: const Icon(Icons.play_arrow),
                      label: Text('開始測驗（實際出題 ${min(_count, poolCount)} 題）'),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      );
    }

    if (_phase == _ExamPhase.running) {
      final q = _examQuestions[_currentIdx];
      return ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      Icon(
                        Icons.timer,
                        size: 18,
                        color: _remainingSeconds <= 60 ? WashiColors.shu : WashiColors.ai,
                      ),
                      const SizedBox(width: 6),
                      Text(
                        _formatTime(_remainingSeconds),
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          color: _remainingSeconds <= 60 ? WashiColors.shu : null,
                        ),
                      ),
                    ],
                  ),
                  FilledButton(
                    onPressed: _finishExam,
                    style: FilledButton.styleFrom(backgroundColor: WashiColors.matcha),
                    child: const Text('交卷結算'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          QuestionCard(
            question: q,
            selectedIndex: _userAnswers[_currentIdx],
            showResult: false,
            showFurigana: widget.settings.showFurigana,
            isBookmarked: widget.stats.bookmarkIds.contains(q.id),
            onToggleBookmark: () => widget.onToggleBookmark(q.id),
            tts: widget.tts,
            speechRate: widget.settings.speechRate,
            showOptionAudio: widget.settings.showOptionAudio,
            questionNumber: _currentIdx + 1,
            totalQuestions: _examQuestions.length,
            onSelect: (optIdx) => setState(() => _userAnswers[_currentIdx] = optIdx),
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              OutlinedButton(
                onPressed: _currentIdx > 0 ? () => setState(() => _currentIdx--) : null,
                child: const Text('上一題'),
              ),
              if (_currentIdx < _examQuestions.length - 1)
                FilledButton(
                  onPressed: () => setState(() => _currentIdx++),
                  child: const Text('下一題'),
                )
              else
                FilledButton(
                  onPressed: _finishExam,
                  style: FilledButton.styleFrom(backgroundColor: WashiColors.matcha),
                  child: const Text('提交試卷'),
                ),
            ],
          ),
        ],
      );
    }

    // Result Phase with JLPT 180-point scaled scoring
    final langItems = <(JlptQuestion, int?)>[];
    final readItems = <(JlptQuestion, int?)>[];
    for (var i = 0; i < _examQuestions.length; i++) {
      final q = _examQuestions[i];
      if (q.category == QuestionCategory.reading) {
        readItems.add((q, _userAnswers[i]));
      } else {
        langItems.add((q, _userAnswers[i]));
      }
    }

    final hasLang = langItems.isNotEmpty;
    final hasRead = readItems.isNotEmpty;
    final langCorrect = langItems.where((e) => e.$2 == e.$1.answerIndex).length;
    final readCorrect = readItems.where((e) => e.$2 == e.$1.answerIndex).length;
    final langScore = hasLang ? ((langCorrect / langItems.length) * 120).round() : 0;
    final readScore = hasRead ? ((readCorrect / readItems.length) * 60).round() : 0;
    final maxScore = (hasLang ? 120 : 0) + (hasRead ? 60 : 0);
    final totalScore = langScore + readScore;
    final threshold = maxScore == 180 ? 95 : (maxScore * 0.55).round();
    final passed =
        totalScore >= threshold && (!hasLang || langScore >= 38) && (!hasRead || readScore >= 19);

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  passed ? '合格目安達成' : '未達合格基準（請再接再厲）',
                  style: TextStyle(
                    fontWeight: FontWeight.w600,
                    color: passed ? WashiColors.matcha : WashiColors.shu,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  '$totalScore / $maxScore 分',
                  style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                if (hasLang) Text('言語知識（語彙・文法）：$langScore / 120 分（門檻 38）'),
                if (hasRead) Text('讀解：$readScore / 60 分（門檻 19）'),
                const SizedBox(height: 14),
                FilledButton.icon(
                  onPressed: () => setState(() => _phase = _ExamPhase.setup),
                  icon: const Icon(Icons.refresh),
                  label: const Text('再測驗一次'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        ..._examQuestions.asMap().entries.map((entry) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: QuestionCard(
              question: entry.value,
              selectedIndex: _userAnswers[entry.key],
              showResult: true,
              showFurigana: widget.settings.showFurigana,
              isBookmarked: widget.stats.bookmarkIds.contains(entry.value.id),
              onToggleBookmark: () => widget.onToggleBookmark(entry.value.id),
              tts: widget.tts,
              speechRate: widget.settings.speechRate,
              showOptionAudio: widget.settings.showOptionAudio,
              questionNumber: entry.key + 1,
              totalQuestions: _examQuestions.length,
              onSelect: (_) {},
            ),
          );
        }),
      ],
    );
  }
}
