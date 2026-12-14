import 'package:flutter/material.dart';
import '../models/jlpt_models.dart';
import '../services/news_service.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/question_card.dart';

class NewsScreen extends StatefulWidget {
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final void Function(JlptQuestion, bool) onAnswer;
  final ValueChanged<String> onToggleBookmark;

  const NewsScreen({
    super.key,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.onAnswer,
    required this.onToggleBookmark,
  });

  @override
  State<NewsScreen> createState() => _NewsScreenState();
}

class _NewsScreenState extends State<NewsScreen> {
  String _catFile = 'cat0.xml';
  List<NewsArticle> _articles = [];
  List<JlptQuestion> _questions = [];
  final Map<String, int> _answers = {};
  final Map<String, NewsAnalysis> _analyses = {};
  String? _expandedId;
  bool _loading = false;
  String? _error;
  bool _quizMode = false;
  int _quizIndex = 0;

  @override
  void initState() {
    super.initState();
    _loadNews(_catFile);
  }

  Future<void> _loadNews(String cat) async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await NewsService.fetchNhkNews(cat);
      final qs = await NewsService.generateQuestions(list);
      if (!mounted) return;
      setState(() {
        _articles = list;
        _questions = qs;
        _answers.clear();
        _quizIndex = 0;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = '無法取得 NHK 新聞（請確認裝置已連線網路）：$e';
        _loading = false;
      });
    }
  }

  Future<void> _speak(String text) async {
    final err = await widget.tts.speak(text, rate: widget.settings.speechRate);
    if (err != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '日本即時新聞＆自動出題',
                            style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
                          ),
                          SizedBox(height: 2),
                          Text(
                            'Android 原生直連 NHK 公開新聞，可朗讀、看單字文法解析或刷題',
                            style: TextStyle(fontSize: 12),
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      onPressed: _loading ? null : () => _loadNews(_catFile),
                      icon: const Icon(Icons.refresh),
                      tooltip: '重新抓取',
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: NewsService.categories.map((c) {
                      return Padding(
                        padding: const EdgeInsets.only(right: 6),
                        child: ChoiceChip(
                          label: Text(c.$2, style: const TextStyle(fontSize: 12)),
                          selected: _catFile == c.$1,
                          onSelected: (_) {
                            setState(() {
                              _catFile = c.$1;
                              _quizMode = false;
                            });
                            _loadNews(c.$1);
                          },
                          visualDensity: VisualDensity.compact,
                        ),
                      );
                    }).toList(),
                  ),
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: _questions.isEmpty
                      ? null
                      : () => setState(() => _quizMode = !_quizMode),
                  icon: Icon(_quizMode ? Icons.article : Icons.auto_awesome, size: 18),
                  label: Text(
                    _quizMode ? '返回新聞列表' : '開始新聞刷題 (${_questions.length} 題)',
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),

        if (_error != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(_error!, style: const TextStyle(color: WashiColors.shu)),
            ),
          )
        else if (_loading)
          const Padding(
            padding: EdgeInsets.all(40),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (_quizMode && _questions.isNotEmpty) ...[
          QuestionCard(
            question: _questions[_quizIndex],
            selectedIndex: _answers[_questions[_quizIndex].id],
            showResult: _answers.containsKey(_questions[_quizIndex].id),
            showFurigana: widget.settings.showFurigana,
            isBookmarked: widget.stats.bookmarkIds.contains(_questions[_quizIndex].id),
            onToggleBookmark: () => widget.onToggleBookmark(_questions[_quizIndex].id),
            tts: widget.tts,
            speechRate: widget.settings.speechRate,
            showOptionAudio: widget.settings.showOptionAudio,
            questionNumber: _quizIndex + 1,
            totalQuestions: _questions.length,
            onSelect: (optIdx) {
              final q = _questions[_quizIndex];
              if (_answers.containsKey(q.id)) return;
              setState(() => _answers[q.id] = optIdx);
              widget.onAnswer(q, optIdx == q.answerIndex);
            },
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              OutlinedButton(
                onPressed: _quizIndex > 0 ? () => setState(() => _quizIndex--) : null,
                child: const Text('上一題'),
              ),
              FilledButton(
                onPressed: _quizIndex < _questions.length - 1
                    ? () => setState(() => _quizIndex++)
                    : null,
                child: const Text('下一題'),
              ),
            ],
          ),
        ] else
          ..._articles.map((art) {
            final isExpanded = _expandedId == art.id;
            final analysis = _analyses[art.id];
            return Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Chip(
                            label: Text(art.categoryLabel, style: const TextStyle(fontSize: 11)),
                            visualDensity: VisualDensity.compact,
                          ),
                          Row(
                            children: [
                              TextButton.icon(
                                onPressed: () async {
                                  if (isExpanded) {
                                    setState(() => _expandedId = null);
                                    return;
                                  }
                                  setState(() => _expandedId = art.id);
                                  if (!_analyses.containsKey(art.id)) {
                                    final res = await NewsService.analyzeArticle(art);
                                    if (mounted) {
                                      setState(() => _analyses[art.id] = res);
                                    }
                                  }
                                },
                                icon: const Icon(Icons.menu_book, size: 16),
                                label: Text(
                                  isExpanded ? '收起解析' : '單字與文法',
                                  style: const TextStyle(fontSize: 12),
                                ),
                              ),
                              IconButton(
                                onPressed: () => _speak('${art.title}。${art.description}'),
                                icon: const Icon(Icons.volume_up, size: 20),
                                tooltip: '朗讀新聞',
                              ),
                            ],
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        art.title,
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        art.description,
                        style: TextStyle(fontSize: 13, color: subColor, height: 1.6),
                      ),
                      if (isExpanded && analysis != null) ...[
                        const Divider(height: 24),
                        Text(
                          '重點文法解析 (${analysis.grammars.length})',
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: WashiColors.ai,
                          ),
                        ),
                        const SizedBox(height: 6),
                        if (analysis.grammars.isEmpty)
                          Text('未偵測到特定複合句型', style: TextStyle(fontSize: 12, color: subColor))
                        else
                          ...analysis.grammars.map(
                            (g) => Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: Text(
                                '【${g.level.code}】${g.pattern} — ${g.meaning}\n${g.explanation}',
                                style: const TextStyle(fontSize: 12, height: 1.5),
                              ),
                            ),
                          ),
                        const SizedBox(height: 10),
                        Text(
                          '重點單字 (${analysis.vocabs.length})',
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: WashiColors.ai,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: analysis.vocabs
                              .map(
                                (v) => ActionChip(
                                  avatar: const Icon(Icons.volume_up, size: 14),
                                  label: Text(
                                    '${v.expr}（${v.reading}）${v.meaning}',
                                    style: const TextStyle(fontSize: 11),
                                  ),
                                  onPressed: () => _speak(v.expr),
                                ),
                              )
                              .toList(),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            );
          }),
      ],
    );
  }
}
