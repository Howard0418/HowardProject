import 'package:flutter/material.dart';
import 'models/jlpt_models.dart';
import 'screens/anime_song_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/exam_screen.dart';
import 'screens/flashcard_screen.dart';
import 'screens/news_screen.dart';
import 'screens/notebook_settings_screen.dart';
import 'screens/practice_screen.dart';
import 'services/storage_service.dart';
import 'services/tts_service.dart';
import 'services/vocab_loader.dart';
import 'theme/washi_theme.dart';

void main() {
  runApp(const KotonohaJlptApp());
}

class KotonohaJlptApp extends StatefulWidget {
  const KotonohaJlptApp({super.key});

  @override
  State<KotonohaJlptApp> createState() => _KotonohaJlptAppState();
}

class _KotonohaJlptAppState extends State<KotonohaJlptApp> {
  final StorageService _storage = StorageService();
  final TtsService _tts = TtsService();

  int _tabIndex = 0;
  bool _loading = true;
  List<JlptQuestion> _questions = [];
  StudyStats _stats = const StudyStats();
  AppSettings _settings = const AppSettings();

  JlptLevel? _practiceLevel;
  PracticeSource _practiceSource = PracticeSource.all;
  int _navVersion = 0;

  @override
  void initState() {
    super.initState();
    _initApp();
  }

  Future<void> _initApp() async {
    final results = await Future.wait([
      VocabLoader.loadAllQuestions(),
      _storage.loadStats(),
      _storage.loadSettings(),
    ]);
    await _tts.init();
    if (!mounted) return;
    setState(() {
      _questions = results[0] as List<JlptQuestion>;
      _stats = results[1] as StudyStats;
      _settings = results[2] as AppSettings;
      _loading = false;
    });
  }

  void _recordAnswer(JlptQuestion q, bool isCorrect) {
    final next = _storage.recordAnswer(_stats, q, isCorrect);
    setState(() => _stats = next);
    _storage.saveStats(next);
  }

  void _toggleBookmark(String id) {
    final nextBookmarks = List<String>.from(_stats.bookmarkIds);
    if (nextBookmarks.contains(id)) {
      nextBookmarks.remove(id);
    } else {
      nextBookmarks.insert(0, id);
    }
    final next = StudyStats(
      totalAnswered: _stats.totalAnswered,
      totalCorrect: _stats.totalCorrect,
      streakDays: _stats.streakDays,
      lastStudyDate: _stats.lastStudyDate,
      todayCount: _stats.todayCount,
      history: _stats.history,
      wrongIds: _stats.wrongIds,
      wrongStreaks: _stats.wrongStreaks,
      bookmarkIds: nextBookmarks,
    );
    setState(() => _stats = next);
    _storage.saveStats(next);
  }

  void _removeWrong(String id) {
    final nextWrong = List<String>.from(_stats.wrongIds)..remove(id);
    final nextStreaks = Map<String, int>.from(_stats.wrongStreaks)..remove(id);
    final next = StudyStats(
      totalAnswered: _stats.totalAnswered,
      totalCorrect: _stats.totalCorrect,
      streakDays: _stats.streakDays,
      lastStudyDate: _stats.lastStudyDate,
      todayCount: _stats.todayCount,
      history: _stats.history,
      wrongIds: nextWrong,
      wrongStreaks: nextStreaks,
      bookmarkIds: _stats.bookmarkIds,
    );
    setState(() => _stats = next);
    _storage.saveStats(next);
  }

  void _updateSettings(AppSettings next) {
    setState(() => _settings = next);
    _storage.saveSettings(next);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ことのは JLPT',
      debugShowCheckedModeBanner: false,
      theme: buildWashiTheme(isDark: _settings.isDark),
      home: _loading
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : LayoutBuilder(
              builder: (context, constraints) {
                final isTablet = constraints.maxWidth >= 600;
                final destinations = const [
                  (Icons.home_outlined, Icons.home, '總覽'),
                  (Icons.menu_book_outlined, Icons.menu_book, '練習'),
                  (Icons.layers_outlined, Icons.layers, '閃卡'),
                  (Icons.newspaper_outlined, Icons.newspaper, '新聞'),
                  (Icons.music_note_outlined, Icons.music_note, '動漫歌'),
                  (Icons.assignment_outlined, Icons.assignment, '測驗'),
                  (Icons.bookmarks_outlined, Icons.bookmarks, '管理'),
                ];

                final body = IndexedStack(
                  index: _tabIndex,
                  children: [
                    DashboardScreen(
                      stats: _stats,
                      questions: _questions,
                      onStartPractice: (lvl) => setState(() {
                        _practiceLevel = lvl;
                        _practiceSource = PracticeSource.all;
                        _navVersion++;
                        _tabIndex = 1;
                      }),
                      onStartExam: () => setState(() => _tabIndex = 5),
                      onOpenWrongNotebook: () => setState(() => _tabIndex = 6),
                    ),
                    PracticeScreen(
                      questions: _questions,
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      initialLevel: _practiceLevel,
                      initialSource: _practiceSource,
                      navVersion: _navVersion,
                      onAnswer: _recordAnswer,
                      onToggleBookmark: _toggleBookmark,
                      onRemoveWrong: _removeWrong,
                    ),
                    FlashcardScreen(
                      questions: _questions,
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      onToggleBookmark: _toggleBookmark,
                    ),
                    NewsScreen(
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      onAnswer: _recordAnswer,
                      onToggleBookmark: _toggleBookmark,
                    ),
                    AnimeSongScreen(
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      onAnswer: _recordAnswer,
                      onToggleBookmark: _toggleBookmark,
                    ),
                    ExamScreen(
                      questions: _questions,
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      onAnswer: _recordAnswer,
                      onToggleBookmark: _toggleBookmark,
                    ),
                    NotebookSettingsScreen(
                      questions: _questions,
                      stats: _stats,
                      settings: _settings,
                      tts: _tts,
                      onUpdateSettings: _updateSettings,
                      onRemoveWrong: _removeWrong,
                      onToggleBookmark: _toggleBookmark,
                      onPracticeWrong: () => setState(() {
                        _practiceLevel = null;
                        _practiceSource = PracticeSource.wrong;
                        _navVersion++;
                        _tabIndex = 1;
                      }),
                      onResetData: () async {
                        await _storage.clearAll();
                        setState(() => _stats = const StudyStats());
                      },
                    ),
                  ],
                );

                return Scaffold(
                  appBar: AppBar(
                    title: const Text(
                      'ことのは JLPT',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
                    ),
                    actions: [
                      IconButton(
                        onPressed: () => _updateSettings(
                          _settings.copyWith(showFurigana: !_settings.showFurigana),
                        ),
                        icon: Icon(
                          _settings.showFurigana ? Icons.visibility : Icons.visibility_off,
                        ),
                        tooltip: '切換振假名',
                      ),
                      IconButton(
                        onPressed: () => _updateSettings(
                          _settings.copyWith(isDark: !_settings.isDark),
                        ),
                        icon: Icon(_settings.isDark ? Icons.light_mode : Icons.dark_mode),
                        tooltip: '日／夜模式',
                      ),
                    ],
                  ),
                  body: isTablet
                      ? Row(
                          children: [
                            NavigationRail(
                              selectedIndex: _tabIndex,
                              onDestinationSelected: (i) => setState(() => _tabIndex = i),
                              labelType: NavigationRailLabelType.all,
                              destinations: destinations
                                  .map(
                                    (d) => NavigationRailDestination(
                                      icon: Icon(d.$1),
                                      selectedIcon: Icon(d.$2),
                                      label: Text(d.$3),
                                    ),
                                  )
                                  .toList(),
                            ),
                            const VerticalDivider(width: 1),
                            Expanded(child: body),
                          ],
                        )
                      : body,
                  bottomNavigationBar: isTablet
                      ? null
                      : NavigationBar(
                          selectedIndex: _tabIndex,
                          onDestinationSelected: (i) => setState(() => _tabIndex = i),
                          destinations: destinations
                              .map(
                                (d) => NavigationDestination(
                                  icon: Icon(d.$1),
                                  selectedIcon: Icon(d.$2),
                                  label: d.$3,
                                ),
                              )
                              .toList(),
                        ),
                );
              },
            ),
    );
  }
}
