import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/ruby_text.dart';

class NotebookSettingsScreen extends StatelessWidget {
  final List<JlptQuestion> questions;
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final ValueChanged<AppSettings> onUpdateSettings;
  final ValueChanged<String> onRemoveWrong;
  final ValueChanged<String> onToggleBookmark;
  final VoidCallback onPracticeWrong;
  final VoidCallback onResetData;

  const NotebookSettingsScreen({
    super.key,
    required this.questions,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.onUpdateSettings,
    required this.onRemoveWrong,
    required this.onToggleBookmark,
    required this.onPracticeWrong,
    required this.onResetData,
  });

  @override
  Widget build(BuildContext context) {
    final wrongList =
        questions.where((q) => stats.wrongIds.contains(q.id)).take(50).toList();
    final bookmarkList =
        questions.where((q) => stats.bookmarkIds.contains(q.id)).take(50).toList();

    return DefaultTabController(
      length: 3,
      child: Column(
        children: [
          const TabBar(
            tabs: [
              Tab(text: '錯題本'),
              Tab(text: '收藏夾'),
              Tab(text: '設定開關'),
            ],
          ),
          Expanded(
            child: TabBarView(
              children: [
                // Wrong Notebook
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    if (stats.wrongIds.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: FilledButton.icon(
                          onPressed: onPracticeWrong,
                          style: FilledButton.styleFrom(backgroundColor: WashiColors.shu),
                          icon: const Icon(Icons.refresh),
                          label: Text('重練全部錯題 (${stats.wrongIds.length} 題)'),
                        ),
                      ),
                    if (wrongList.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(32),
                        child: Center(child: Text('目前沒有待複習錯題。連續答對 2 次會自動移出。')),
                      )
                    else
                      ...wrongList.map((q) {
                        final streak = stats.wrongStreaks[q.id] ?? 0;
                        return Card(
                          margin: const EdgeInsets.only(bottom: 10),
                          child: ListTile(
                            title: RubyText(
                              text: q.prompt,
                              showFurigana: settings.showFurigana,
                              fontSize: 15,
                            ),
                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 6),
                              child: Text(
                                '${q.level.code}・熟練度 $streak/2・正解：${TtsService.stripMarkup(q.options[q.answerIndex])}',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            trailing: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                IconButton(
                                  onPressed: () => tts.speak(q.audioText, rate: settings.speechRate),
                                  icon: const Icon(Icons.volume_up, size: 18),
                                ),
                                IconButton(
                                  onPressed: () => onRemoveWrong(q.id),
                                  icon: const Icon(Icons.delete_outline, size: 18),
                                ),
                              ],
                            ),
                          ),
                        );
                      }),
                  ],
                ),

                // Bookmarks
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: bookmarkList.isEmpty
                      ? const [
                          Padding(
                            padding: EdgeInsets.all(32),
                            child: Center(child: Text('目前沒有收藏題目。')),
                          ),
                        ]
                      : bookmarkList.map((q) {
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: RubyText(
                                text: q.prompt,
                                showFurigana: settings.showFurigana,
                                fontSize: 15,
                              ),
                              subtitle: Padding(
                                padding: const EdgeInsets.only(top: 6),
                                child: Text(
                                  '${q.level.code}・${q.explanation}',
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(fontSize: 12),
                                ),
                              ),
                              trailing: IconButton(
                                onPressed: () => onToggleBookmark(q.id),
                                icon: const Icon(Icons.bookmark, color: WashiColors.ai),
                              ),
                            ),
                          );
                        }).toList(),
                ),

                // Settings Toggles
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Card(
                      child: Column(
                        children: [
                          SwitchListTile(
                            title: const Text('墨夜深色模式'),
                            subtitle: const Text('夜間閱讀更護眼'),
                            value: settings.isDark,
                            onChanged: (v) => onUpdateSettings(settings.copyWith(isDark: v)),
                          ),
                          SwitchListTile(
                            title: const Text('顯示漢字振假名（ふりがな）'),
                            subtitle: const Text('關閉可測試純漢字閱讀'),
                            value: settings.showFurigana,
                            onChanged: (v) =>
                                onUpdateSettings(settings.copyWith(showFurigana: v)),
                          ),
                          SwitchListTile(
                            title: const Text('切換題目自動朗讀'),
                            value: settings.autoSpeakPrompt,
                            onChanged: (v) =>
                                onUpdateSettings(settings.copyWith(autoSpeakPrompt: v)),
                          ),
                          SwitchListTile(
                            title: const Text('作答後自動朗讀正解'),
                            value: settings.autoSpeakAnswer,
                            onChanged: (v) =>
                                onUpdateSettings(settings.copyWith(autoSpeakAnswer: v)),
                          ),
                          SwitchListTile(
                            title: const Text('選項旁顯示發音按鈕'),
                            value: settings.showOptionAudio,
                            onChanged: (v) =>
                                onUpdateSettings(settings.copyWith(showOptionAudio: v)),
                          ),
                          ListTile(
                            title: const Text('語音朗讀速度'),
                            subtitle: Slider(
                              min: 0.3,
                              max: 0.75,
                              divisions: 3,
                              value: settings.speechRate.clamp(0.3, 0.75),
                              label: settings.speechRate <= 0.35
                                  ? '慢速'
                                  : settings.speechRate >= 0.65
                                      ? '偏快'
                                      : '標準',
                              onChanged: (v) =>
                                  onUpdateSettings(settings.copyWith(speechRate: v)),
                            ),
                            trailing: IconButton(
                              icon: const Icon(Icons.volume_up),
                              onPressed: () => tts.speak(
                                'こんにちは、今日も日本語を頑張りましょう。',
                                rate: settings.speechRate,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),
                    OutlinedButton.icon(
                      onPressed: onResetData,
                      icon: const Icon(Icons.delete_forever, color: WashiColors.shu),
                      label: const Text(
                        '清除本機學習紀錄',
                        style: TextStyle(color: WashiColors.shu),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
