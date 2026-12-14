import 'dart:math';
import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/ruby_text.dart';

class FlashcardScreen extends StatefulWidget {
  final List<JlptQuestion> questions;
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final ValueChanged<String> onToggleBookmark;

  const FlashcardScreen({
    super.key,
    required this.questions,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.onToggleBookmark,
  });

  @override
  State<FlashcardScreen> createState() => _FlashcardScreenState();
}

class _FlashcardScreenState extends State<FlashcardScreen> {
  JlptLevel? _level;
  int _shuffleSeed = 0;
  int _index = 0;
  bool _flipped = false;

  List<JlptQuestion> get _cards {
    final list = widget.questions
        .where((q) => _level == null || q.level == _level)
        .toList();
    if (_shuffleSeed > 0) {
      list.shuffle(Random(_shuffleSeed));
    }
    return list;
  }

  Future<void> _speak(String text) async {
    final err = await widget.tts.speak(text, rate: widget.settings.speechRate);
    if (err != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final cards = _cards;
    final safeIdx = cards.isEmpty ? 0 : _index.clamp(0, cards.length - 1);
    final card = cards.isEmpty ? null : cards[safeIdx];
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  ChoiceChip(
                    label: const Text('全部', style: TextStyle(fontSize: 12)),
                    selected: _level == null,
                    onSelected: (_) => setState(() {
                      _level = null;
                      _index = 0;
                      _flipped = false;
                    }),
                  ),
                  const SizedBox(width: 6),
                  ...JlptLevel.values.map(
                    (lvl) => Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: ChoiceChip(
                        label: Text(lvl.code, style: const TextStyle(fontSize: 12)),
                        selected: _level == lvl,
                        onSelected: (_) => setState(() {
                          _level = lvl;
                          _index = 0;
                          _flipped = false;
                        }),
                      ),
                    ),
                  ),
                  ActionChip(
                    avatar: const Icon(Icons.shuffle, size: 16),
                    label: const Text('洗牌', style: TextStyle(fontSize: 12)),
                    onPressed: () => setState(() {
                      _shuffleSeed++;
                      _index = 0;
                      _flipped = false;
                    }),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 16),

        if (card == null)
          const Center(child: Text('沒有閃卡'))
        else
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        '${card.level.code}・${card.category.label}・${safeIdx + 1}/${cards.length}',
                        style: TextStyle(fontSize: 12, color: subColor),
                      ),
                      Row(
                        children: [
                          IconButton(
                            onPressed: () => _speak(card.audioText),
                            icon: const Icon(Icons.volume_up),
                          ),
                          IconButton(
                            onPressed: () => widget.onToggleBookmark(card.id),
                            icon: Icon(
                              widget.stats.bookmarkIds.contains(card.id)
                                  ? Icons.bookmark
                                  : Icons.bookmark_border,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  GestureDetector(
                    onTap: () => setState(() => _flipped = !_flipped),
                    onHorizontalDragEnd: (details) {
                      if ((details.primaryVelocity ?? 0) < -200) {
                        setState(() {
                          _flipped = false;
                          _index = (safeIdx + 1) % cards.length;
                        });
                      } else if ((details.primaryVelocity ?? 0) > 200) {
                        setState(() {
                          _flipped = false;
                          _index = safeIdx > 0 ? safeIdx - 1 : cards.length - 1;
                        });
                      }
                    },
                    child: Container(
                      width: double.infinity,
                      constraints: const BoxConstraints(minHeight: 220),
                      padding: const EdgeInsets.all(20),
                      decoration: BoxDecoration(
                        color: isDark ? WashiColors.darkMuted : WashiColors.washi,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Center(
                        child: !_flipped
                            ? Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Text(
                                    '點擊翻面・左右滑動切卡',
                                    style: TextStyle(fontSize: 11, color: subColor),
                                  ),
                                  const SizedBox(height: 12),
                                  Text(
                                    card.keyPoint ?? card.audioText,
                                    textAlign: TextAlign.center,
                                    style: const TextStyle(
                                      fontSize: 22,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                  const SizedBox(height: 10),
                                  RubyText(
                                    text: card.prompt,
                                    showFurigana: widget.settings.showFurigana,
                                    fontSize: 15,
                                  ),
                                ],
                              )
                            : Column(
                                mainAxisSize: MainAxisSize.min,
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '正解：${TtsService.stripMarkup(card.options[card.answerIndex])}',
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w600,
                                      color: WashiColors.matcha,
                                    ),
                                  ),
                                  const SizedBox(height: 8),
                                  Text(
                                    card.audioText,
                                    style: const TextStyle(fontSize: 16),
                                  ),
                                  const SizedBox(height: 10),
                                  Text(
                                    card.explanation,
                                    style: TextStyle(
                                      fontSize: 13,
                                      color: subColor,
                                      height: 1.5,
                                    ),
                                  ),
                                ],
                              ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      OutlinedButton.icon(
                        onPressed: () => setState(() {
                          _flipped = false;
                          _index = safeIdx > 0 ? safeIdx - 1 : cards.length - 1;
                        }),
                        icon: const Icon(Icons.chevron_left),
                        label: const Text('上一張'),
                      ),
                      FilledButton.icon(
                        onPressed: () => setState(() {
                          _flipped = false;
                          _index = (safeIdx + 1) % cards.length;
                        }),
                        icon: const Icon(Icons.chevron_right),
                        label: const Text('下一張'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
