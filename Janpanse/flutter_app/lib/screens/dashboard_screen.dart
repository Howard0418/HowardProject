import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../theme/washi_theme.dart';

class DashboardScreen extends StatelessWidget {
  final StudyStats stats;
  final List<JlptQuestion> questions;
  final ValueChanged<JlptLevel?> onStartPractice;
  final VoidCallback onStartExam;
  final VoidCallback onOpenWrongNotebook;

  const DashboardScreen({
    super.key,
    required this.stats,
    required this.questions,
    required this.onStartPractice,
    required this.onStartExam,
    required this.onOpenWrongNotebook,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;
    final accuracy = stats.totalAnswered > 0
        ? ((stats.totalCorrect / stats.totalAnswered) * 100).round()
        : 0;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // Hero Card
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '毎日の積み重ね',
                  style: TextStyle(fontSize: 12, letterSpacing: 2, color: subColor),
                ),
                const SizedBox(height: 4),
                const Text(
                  '今日の日語練習',
                  style: TextStyle(fontSize: 24, fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 6),
                Text(
                  '收錄 N5～N1 離線題庫（共 ${questions.length} 題），支援 Android 原生發音、振假名切換與平板雙欄讀解。',
                  style: TextStyle(fontSize: 13, color: subColor, height: 1.5),
                ),
                const SizedBox(height: 16),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    FilledButton.icon(
                      onPressed: () => onStartPractice(null),
                      icon: const Icon(Icons.menu_book, size: 18),
                      label: const Text('開始自由練習'),
                    ),
                    OutlinedButton.icon(
                      onPressed: onStartExam,
                      icon: const Icon(Icons.assignment_turned_in, size: 18),
                      label: const Text('進入模擬測驗'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        // Metrics Grid (2 cols on phone, 4 cols on tablet)
        LayoutBuilder(
          builder: (context, constraints) {
            final cols = constraints.maxWidth >= 650 ? 4 : 2;
            return GridView.count(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              crossAxisCount: cols,
              mainAxisSpacing: 12,
              crossAxisSpacing: 12,
              childAspectRatio: cols == 4 ? 1.7 : 1.9,
              children: [
                _MetricCard(
                  title: '今日已練習',
                  value: '${stats.todayCount} 題',
                  icon: Icons.check_circle_outline,
                  iconColor: WashiColors.matcha,
                ),
                _MetricCard(
                  title: '累計正確率',
                  value: '$accuracy%',
                  subtitle: '${stats.totalCorrect}/${stats.totalAnswered}',
                  icon: Icons.insights,
                  iconColor: WashiColors.ai,
                ),
                _MetricCard(
                  title: '連續練習',
                  value: '${stats.streakDays} 天',
                  icon: Icons.local_fire_department,
                  iconColor: WashiColors.shu,
                ),
                InkWell(
                  onTap: onOpenWrongNotebook,
                  borderRadius: BorderRadius.circular(14),
                  child: _MetricCard(
                    title: '待複習錯題',
                    value: '${stats.wrongIds.length} 題',
                    icon: Icons.refresh,
                    iconColor: WashiColors.shu,
                  ),
                ),
              ],
            );
          },
        ),
        const SizedBox(height: 16),

        // Level Mastery Breakdown
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  '各級別題庫與掌握度',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 4),
                Text(
                  '點擊任一級別直接開始練習',
                  style: TextStyle(fontSize: 12, color: subColor),
                ),
                const SizedBox(height: 14),
                LayoutBuilder(
                  builder: (context, constraints) {
                    final cols = constraints.maxWidth >= 700
                        ? 5
                        : constraints.maxWidth >= 460
                            ? 3
                            : 2;
                    return GridView.count(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      crossAxisCount: cols,
                      mainAxisSpacing: 10,
                      crossAxisSpacing: 10,
                      childAspectRatio: 1.35,
                      children: JlptLevel.values.map((lvl) {
                        final total = questions.where((q) => q.level == lvl).length;
                        final solved = stats.history
                            .where((h) => h.level == lvl && h.isCorrect)
                            .map((h) => h.questionId)
                            .toSet()
                            .length;
                        final ratio = total > 0 ? (solved / total).clamp(0.0, 1.0) : 0.0;

                        return InkWell(
                          onTap: () => onStartPractice(lvl),
                          borderRadius: BorderRadius.circular(10),
                          child: Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: isDark ? WashiColors.darkMuted : WashiColors.washi,
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(
                                color: isDark ? WashiColors.darkLine : WashiColors.line,
                              ),
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      lvl.code,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w700,
                                        color: WashiColors.ai,
                                      ),
                                    ),
                                    Icon(Icons.arrow_forward, size: 14, color: subColor),
                                  ],
                                ),
                                Text(lvl.desc, style: TextStyle(fontSize: 11, color: subColor)),
                                Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      '掌握 $solved / $total',
                                      style: TextStyle(fontSize: 11, color: subColor),
                                    ),
                                    const SizedBox(height: 4),
                                    LinearProgressIndicator(
                                      value: ratio,
                                      minHeight: 5,
                                      borderRadius: BorderRadius.circular(4),
                                      color: WashiColors.matcha,
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        );
                      }).toList(),
                    );
                  },
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _MetricCard extends StatelessWidget {
  final String title;
  final String value;
  final String? subtitle;
  final IconData icon;
  final Color iconColor;

  const _MetricCard({
    required this.title,
    required this.value,
    this.subtitle,
    required this.icon,
    required this.iconColor,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(title, style: TextStyle(fontSize: 12, color: subColor)),
                Icon(icon, size: 18, color: iconColor),
              ],
            ),
            Row(
              crossAxisAlignment: CrossAxisAlignment.baseline,
              textBaseline: TextBaseline.alphabetic,
              children: [
                Text(
                  value,
                  style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600),
                ),
                if (subtitle != null) ...[
                  const SizedBox(width: 6),
                  Text(subtitle!, style: TextStyle(fontSize: 11, color: subColor)),
                ],
              ],
            ),
          ],
        ),
      ),
    );
  }
}
