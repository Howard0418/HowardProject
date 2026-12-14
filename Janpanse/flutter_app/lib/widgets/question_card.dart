import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import 'ruby_text.dart';

class QuestionCard extends StatefulWidget {
  final JlptQuestion question;
  final int? selectedIndex;
  final ValueChanged<int> onSelect;
  final bool showResult;
  final bool showFurigana;
  final bool isBookmarked;
  final VoidCallback onToggleBookmark;
  final TtsService tts;
  final double speechRate;
  final bool listeningMode;
  final bool showOptionAudio;
  final int? questionNumber;
  final int? totalQuestions;
  final int? wrongStreak;

  const QuestionCard({
    super.key,
    required this.question,
    required this.selectedIndex,
    required this.onSelect,
    required this.showResult,
    required this.showFurigana,
    required this.isBookmarked,
    required this.onToggleBookmark,
    required this.tts,
    required this.speechRate,
    this.listeningMode = false,
    this.showOptionAudio = true,
    this.questionNumber,
    this.totalQuestions,
    this.wrongStreak,
  });

  @override
  State<QuestionCard> createState() => _QuestionCardState();
}

class _QuestionCardState extends State<QuestionCard> {
  List<int?> _slots = [null, null, null, null];

  @override
  void didUpdateWidget(covariant QuestionCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.question.id != widget.question.id) {
      _slots = [null, null, null, null];
    }
  }

  Future<void> _speak(String text) async {
    final err = await widget.tts.speak(text, rate: widget.speechRate);
    if (err != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(err), behavior: SnackBarBehavior.floating),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final q = widget.question;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;
    final lineColor = isDark ? WashiColors.darkLine : WashiColors.line;
    final mutedBg = isDark ? WashiColors.darkMuted : WashiColors.washi;

    final hideText =
        (widget.listeningMode || q.subtype == QuestionSubtype.listeningComprehension) &&
            !widget.showResult;
    final isStar = q.subtype == QuestionSubtype.starReorder;

    return LayoutBuilder(
      builder: (context, constraints) {
        final useSplitPane = q.passage != null && !hideText && constraints.maxWidth >= 700;

        final passageWidget = q.passage != null && !hideText
            ? Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: mutedBg,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: lineColor),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text('本文', style: TextStyle(fontSize: 12, color: subColor)),
                        OutlinedButton.icon(
                          onPressed: () => _speak(q.passage!),
                          icon: const Icon(Icons.volume_up, size: 16),
                          label: const Text('朗讀本文', style: TextStyle(fontSize: 12)),
                          style: OutlinedButton.styleFrom(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            minimumSize: Size.zero,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    RubyText(
                      text: q.passage!,
                      showFurigana: widget.showFurigana,
                      fontSize: 16,
                    ),
                  ],
                ),
              )
            : null;

        final mainBody = Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (hideText)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(24),
                margin: const EdgeInsets.only(bottom: 16),
                decoration: BoxDecoration(
                  color: isDark ? const Color(0xFF233340) : WashiColors.aiSoft,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: WashiColors.ai.withValues(alpha: 0.35)),
                ),
                child: Column(
                  children: [
                    const Icon(Icons.headphones, size: 36, color: WashiColors.ai),
                    const SizedBox(height: 8),
                    const Text(
                      '聽解練習模式：題目原文已隱藏',
                      style: TextStyle(fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      '請點擊播放語音並選出正確答案',
                      style: TextStyle(fontSize: 12, color: subColor),
                    ),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: () => _speak(q.audioText),
                      icon: const Icon(Icons.volume_up),
                      label: const Text('播放題目語音'),
                    ),
                  ],
                ),
              )
            else ...[
              if (!useSplitPane && passageWidget != null) ...[
                passageWidget,
                const SizedBox(height: 16),
              ],
              if (isStar)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text(
                    '請依序點擊下方選項填入 4 個空格，最後以「★」格的選項送出作答：',
                    style: TextStyle(fontSize: 12, color: subColor),
                  ),
                ),
              RubyText(
                text: q.prompt,
                showFurigana: widget.showFurigana,
                fontSize: 18,
                fontWeight: FontWeight.w500,
              ),
              const SizedBox(height: 16),
            ],

            // Star Reorder 4-Slot Builder
            if (isStar && !widget.showResult && !hideText) ...[
              Container(
                padding: const EdgeInsets.all(12),
                margin: const EdgeInsets.only(bottom: 16),
                decoration: BoxDecoration(
                  color: mutedBg,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: lineColor),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text('語順排列區', style: TextStyle(fontSize: 12, color: subColor)),
                        TextButton.icon(
                          onPressed: () => setState(() => _slots = [null, null, null, null]),
                          icon: const Icon(Icons.refresh, size: 14),
                          label: const Text('重排', style: TextStyle(fontSize: 12)),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    GridView.count(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      crossAxisCount: 2,
                      mainAxisSpacing: 8,
                      crossAxisSpacing: 8,
                      childAspectRatio: 3.2,
                      children: List.generate(4, (slotIdx) {
                        final optIdx = _slots[slotIdx];
                        final isStarSlot = slotIdx == 2;
                        return InkWell(
                          onTap: () => setState(() => _slots[slotIdx] = null),
                          child: Container(
                            alignment: Alignment.center,
                            padding: const EdgeInsets.symmetric(horizontal: 8),
                            decoration: BoxDecoration(
                              color: isStarSlot
                                  ? (isDark ? const Color(0xFF233340) : WashiColors.aiSoft)
                                  : Theme.of(context).cardColor,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(
                                color: isStarSlot ? WashiColors.ai : lineColor,
                              ),
                            ),
                            child: optIdx != null
                                ? RubyText(
                                    text: q.options[optIdx],
                                    showFurigana: widget.showFurigana,
                                    fontSize: 14,
                                  )
                                : Text(
                                    isStarSlot ? '★ 空格' : '第 ${slotIdx + 1} 格',
                                    style: TextStyle(fontSize: 12, color: subColor),
                                  ),
                          ),
                        );
                      }),
                    ),
                    if (_slots[2] != null) ...[
                      const SizedBox(height: 10),
                      Align(
                        alignment: Alignment.centerRight,
                        child: FilledButton(
                          onPressed: () => widget.onSelect(_slots[2]!),
                          child: const Text('確認以 ★ 格作答'),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],

            // Options
            ...List.generate(q.options.length, (idx) {
              final opt = q.options[idx];
              final isSelected = widget.selectedIndex == idx;
              final isAnswer = q.answerIndex == idx;
              final placedSlot = isStar && !widget.showResult ? _slots.indexOf(idx) : -1;

              Color borderColor = lineColor;
              Color? bgColor;
              if (widget.showResult) {
                if (isAnswer) {
                  borderColor = WashiColors.matcha;
                  bgColor = WashiColors.matcha.withValues(alpha: 0.14);
                } else if (isSelected && !isAnswer) {
                  borderColor = WashiColors.shu;
                  bgColor = WashiColors.shu.withValues(alpha: 0.14);
                }
              } else if (isSelected || placedSlot != -1) {
                borderColor = WashiColors.ai;
                bgColor = WashiColors.ai.withValues(alpha: 0.10);
              }

              return Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: InkWell(
                  onTap: widget.showResult
                      ? null
                      : () {
                          if (isStar && !hideText) {
                            setState(() {
                              final existing = _slots.indexOf(idx);
                              if (existing != -1) {
                                _slots[existing] = null;
                              } else {
                                final empty = _slots.indexOf(null);
                                if (empty != -1) _slots[empty] = idx;
                              }
                            });
                          } else {
                            widget.onSelect(idx);
                          }
                        },
                  borderRadius: BorderRadius.circular(10),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                    decoration: BoxDecoration(
                      color: bgColor ?? Theme.of(context).cardColor,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: borderColor),
                    ),
                    child: Row(
                      children: [
                        CircleAvatar(
                          radius: 13,
                          backgroundColor: isSelected || (widget.showResult && isAnswer)
                              ? (widget.showResult
                                  ? (isAnswer ? WashiColors.matcha : WashiColors.shu)
                                  : WashiColors.ai)
                              : mutedBg,
                          child: Text(
                            '${idx + 1}',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: isSelected || (widget.showResult && isAnswer)
                                  ? Colors.white
                                  : subColor,
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: RubyText(
                            text: opt,
                            showFurigana: widget.showFurigana,
                            fontSize: 16,
                          ),
                        ),
                        if (widget.showOptionAudio && TtsService.containsJapanese(opt))
                          IconButton(
                            onPressed: () => _speak(opt),
                            icon: Icon(Icons.volume_up, size: 18, color: subColor),
                            tooltip: '朗讀選項',
                            visualDensity: VisualDensity.compact,
                          ),
                        if (placedSlot != -1)
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            decoration: BoxDecoration(
                              color: WashiColors.ai,
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              placedSlot == 2 ? '★' : '第${placedSlot + 1}格',
                              style: const TextStyle(color: Colors.white, fontSize: 11),
                            ),
                          ),
                        if (widget.showResult && isAnswer)
                          const Icon(Icons.check_circle, color: WashiColors.matcha, size: 20),
                        if (widget.showResult && isSelected && !isAnswer)
                          const Icon(Icons.cancel, color: WashiColors.shu, size: 20),
                      ],
                    ),
                  ),
                ),
              );
            }),

            // Explanation Panel
            if (widget.showResult) ...[
              const SizedBox(height: 8),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: (widget.selectedIndex == q.answerIndex
                          ? WashiColors.matcha
                          : WashiColors.shu)
                      .withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: (widget.selectedIndex == q.answerIndex
                            ? WashiColors.matcha
                            : WashiColors.shu)
                        .withValues(alpha: 0.35),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          widget.selectedIndex == null
                              ? '未作答・正解為選項 ${q.answerIndex + 1}'
                              : widget.selectedIndex == q.answerIndex
                                  ? '正解！答對了'
                                  : '可惜！正確答案為選項 ${q.answerIndex + 1}',
                          style: TextStyle(
                            fontWeight: FontWeight.w600,
                            color: widget.selectedIndex == q.answerIndex
                                ? WashiColors.matcha
                                : WashiColors.shu,
                          ),
                        ),
                        if (q.keyPoint != null)
                          Chip(
                            label: Text('考點：${q.keyPoint}', style: const TextStyle(fontSize: 11)),
                            visualDensity: VisualDensity.compact,
                            padding: EdgeInsets.zero,
                          ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(q.explanation, style: const TextStyle(fontSize: 13, height: 1.6)),
                  ],
                ),
              ),
            ],
          ],
        );

        return Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Header meta
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: WashiColors.ai,
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            q.level.code,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 11,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: mutedBg,
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            q.category.label,
                            style: const TextStyle(fontSize: 11),
                          ),
                        ),
                        Text(q.subtype.label, style: TextStyle(fontSize: 12, color: subColor)),
                        if (widget.questionNumber != null && widget.totalQuestions != null)
                          Text(
                            '・ ${widget.questionNumber}/${widget.totalQuestions}',
                            style: TextStyle(fontSize: 12, color: subColor),
                          ),
                        if (widget.wrongStreak != null && widget.wrongStreak! > 0)
                          Text(
                            '複習 ${widget.wrongStreak}/2',
                            style: const TextStyle(fontSize: 11, color: WashiColors.matcha),
                          ),
                      ],
                    ),
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          onPressed: () => _speak(q.audioText),
                          icon: const Icon(Icons.volume_up, size: 20),
                          tooltip: '發音',
                        ),
                        IconButton(
                          onPressed: widget.onToggleBookmark,
                          icon: Icon(
                            widget.isBookmarked ? Icons.bookmark : Icons.bookmark_border,
                            size: 20,
                            color: widget.isBookmarked ? WashiColors.ai : null,
                          ),
                          tooltip: widget.isBookmarked ? '取消收藏' : '收藏',
                        ),
                      ],
                    ),
                  ],
                ),
                Divider(color: lineColor, height: 24),
                if (useSplitPane && passageWidget != null)
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(flex: 5, child: passageWidget),
                      const SizedBox(width: 20),
                      Expanded(flex: 6, child: mainBody),
                    ],
                  )
                else
                  mainBody,
              ],
            ),
          ),
        );
      },
    );
  }
}
