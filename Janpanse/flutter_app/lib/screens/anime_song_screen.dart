import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';
import '../models/jlpt_models.dart';
import '../services/anime_song_service.dart';
import '../services/tts_service.dart';
import '../theme/washi_theme.dart';
import '../widgets/question_card.dart';
import '../widgets/ruby_text.dart';

class AnimeSongScreen extends StatefulWidget {
  final StudyStats stats;
  final AppSettings settings;
  final TtsService tts;
  final void Function(JlptQuestion, bool) onAnswer;
  final ValueChanged<String> onToggleBookmark;

  const AnimeSongScreen({
    super.key,
    required this.stats,
    required this.settings,
    required this.tts,
    required this.onAnswer,
    required this.onToggleBookmark,
  });

  @override
  State<AnimeSongScreen> createState() => _AnimeSongScreenState();
}

class _AnimeSongScreenState extends State<AnimeSongScreen> {
  List<SavedAnimeSong> _songs = [];
  String? _selectedSongId;
  String? _selectedLine;
  LyricAnalysis? _lineAnalysis;

  bool _quizMode = false;
  List<JlptQuestion> _quizQuestions = [];
  int _quizIndex = 0;
  final Map<String, int> _quizAnswers = {};

  @override
  void initState() {
    super.initState();
    _loadSongs();
  }

  Future<void> _loadSongs() async {
    final loaded = await AnimeSongService.loadSongs();
    if (!mounted) return;
    setState(() {
      _songs = loaded;
      _selectedSongId = loaded.isNotEmpty ? loaded.first.id : null;
    });
  }

  Future<void> _speak(String text) async {
    final err = await widget.tts.speak(text, rate: widget.settings.speechRate);
    if (err != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
    }
  }

  Future<void> _openYoutube(String url) async {
    final uri = Uri.tryParse(url);
    if (uri == null) return;
    final launched = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!launched && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('無法開啟 YouTube 連結，請確認網址格式。')),
      );
    }
  }

  Future<void> _showAddSongDialog() async {
    final titleCtrl = TextEditingController();
    final animeCtrl = TextEditingController();
    final ytCtrl = TextEditingController();
    final lyricsCtrl = TextEditingController();
    var fetching = false;
    String? fetchNotice;

    final created = await showDialog<SavedAnimeSong>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('新增動漫歌筆記'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                OutlinedButton.icon(
                  onPressed: () => _openYoutube(
                    'https://www.youtube.com/results?search_query=${Uri.encodeComponent('アニメ OP 歌詞')}',
                  ),
                  icon: const Icon(Icons.search, size: 16),
                  label: const Text('去 YouTube 搜尋點歌', style: TextStyle(fontSize: 12)),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: ytCtrl,
                  keyboardType: TextInputType.url,
                  enableInteractiveSelection: true,
                  decoration: const InputDecoration(
                    labelText: '步驟 1：貼上 YouTube 連結',
                    hintText: 'https://www.youtube.com/watch?v=...',
                  ),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: fetching
                          ? null
                          : () async {
                              final clip = await Clipboard.getData(Clipboard.kTextPlain);
                              final text = clip?.text?.trim() ?? '';
                              if (text.isEmpty) {
                                setDialogState(
                                  () => fetchNotice =
                                      '剪貼簿是空的！請先在 YouTube 按「分享 → 複製連結」再回來按此鈕。',
                                );
                                return;
                              }
                              ytCtrl.text = text;
                              setDialogState(() {
                                fetching = true;
                                fetchNotice = null;
                              });
                              try {
                                final info = await AnimeSongService.fetchYoutubeSongInfo(
                                  text,
                                );
                                if (info.title.isNotEmpty && titleCtrl.text.trim().isEmpty) {
                                  titleCtrl.text = info.title;
                                }
                                if (info.author.isNotEmpty && animeCtrl.text.trim().isEmpty) {
                                  animeCtrl.text = info.author;
                                }
                                if (info.lyrics != null) {
                                  lyricsCtrl.text = info.lyrics!;
                                }
                                setDialogState(() => fetchNotice = info.notice);
                              } catch (e) {
                                setDialogState(() => fetchNotice = '抓取失敗：$e');
                              } finally {
                                setDialogState(() => fetching = false);
                              }
                            },
                      icon: const Icon(Icons.content_paste_go, size: 16),
                      label: Text(
                        fetching ? '抓取中...' : '一鍵貼上並抓取',
                        style: const TextStyle(fontSize: 12),
                      ),
                    ),
                    OutlinedButton.icon(
                      onPressed: fetching
                          ? null
                          : () async {
                              if (ytCtrl.text.trim().isEmpty) return;
                              setDialogState(() {
                                fetching = true;
                                fetchNotice = null;
                              });
                              try {
                                final info = await AnimeSongService.fetchYoutubeSongInfo(
                                  ytCtrl.text,
                                );
                                if (info.title.isNotEmpty && titleCtrl.text.trim().isEmpty) {
                                  titleCtrl.text = info.title;
                                }
                                if (info.author.isNotEmpty && animeCtrl.text.trim().isEmpty) {
                                  animeCtrl.text = info.author;
                                }
                                if (info.lyrics != null) {
                                  lyricsCtrl.text = info.lyrics!;
                                }
                                setDialogState(() => fetchNotice = info.notice);
                              } catch (e) {
                                setDialogState(() => fetchNotice = '抓取失敗：$e');
                              } finally {
                                setDialogState(() => fetching = false);
                              }
                            },
                      icon: const Icon(Icons.download, size: 16),
                      label: const Text('抓取目前網址', style: TextStyle(fontSize: 12)),
                    ),
                  ],
                ),
                if (fetchNotice != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    fetchNotice!,
                    style: const TextStyle(fontSize: 11, color: WashiColors.ai),
                  ),
                  if (lyricsCtrl.text.trim().isEmpty && titleCtrl.text.trim().isNotEmpty)
                    TextButton.icon(
                      onPressed: () => _openYoutube(
                        'https://www.google.com/search?q=${Uri.encodeComponent('${titleCtrl.text.trim()} 歌詞')}',
                      ),
                      icon: const Icon(Icons.search, size: 14),
                      label: const Text('搜尋這首歌的日文歌詞', style: TextStyle(fontSize: 12)),
                    ),
                ],
                TextField(
                  controller: titleCtrl,
                  decoration: const InputDecoration(labelText: '歌曲名稱 *'),
                ),
                TextField(
                  controller: animeCtrl,
                  decoration: const InputDecoration(labelText: '動畫作品／頻道（選填）'),
                ),
                const SizedBox(height: 8),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('日文歌詞 *', style: TextStyle(fontSize: 12)),
                    TextButton.icon(
                      onPressed: () async {
                        final clip = await Clipboard.getData(Clipboard.kTextPlain);
                        final text = clip?.text?.trim() ?? '';
                        if (text.isNotEmpty) {
                          setDialogState(() => lyricsCtrl.text = text);
                        }
                      },
                      icon: const Icon(Icons.content_paste, size: 14),
                      label: const Text('貼上歌詞', style: TextStyle(fontSize: 12)),
                    ),
                  ],
                ),
                TextField(
                  controller: lyricsCtrl,
                  maxLines: 6,
                  enableInteractiveSelection: true,
                  decoration: const InputDecoration(
                    hintText: '每行一句日文歌詞...',
                    border: OutlineInputBorder(),
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('取消'),
            ),
            FilledButton(
              onPressed: () {
                if (titleCtrl.text.trim().isEmpty || lyricsCtrl.text.trim().isEmpty) {
                  return;
                }
                Navigator.pop(
                  ctx,
                  SavedAnimeSong(
                    id: 'song-${DateTime.now().millisecondsSinceEpoch}',
                    title: titleCtrl.text.trim(),
                    animeTitle: animeCtrl.text.trim().isEmpty
                        ? '動漫歌曲'
                        : animeCtrl.text.trim(),
                    youtubeUrl: ytCtrl.text.trim(),
                    lyrics: lyricsCtrl.text.trim(),
                    createdAt: DateTime.now().millisecondsSinceEpoch,
                  ),
                );
              },
              child: const Text('儲存'),
            ),
          ],
        ),
      ),
    );

    if (created != null) {
      final next = [created, ..._songs];
      await AnimeSongService.saveSongs(next);
      if (!mounted) return;
      setState(() {
        _songs = next;
        _selectedSongId = created.id;
        _selectedLine = null;
        _lineAnalysis = null;
        _quizMode = false;
      });
    }
  }

  Future<void> _startQuiz(SavedAnimeSong song) async {
    final qs = await AnimeSongService.generateQuestionsFromSong(song);
    if (!mounted) return;
    if (qs.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('這段歌詞尚未匹配到足夠漢字詞彙，請貼上更多歌詞再試。')),
      );
      return;
    }
    setState(() {
      _quizQuestions = qs;
      _quizAnswers.clear();
      _quizIndex = 0;
      _quizMode = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;

    SavedAnimeSong? currentSong;
    for (final s in _songs) {
      if (s.id == _selectedSongId) {
        currentSong = s;
        break;
      }
    }

    return DefaultTabController(
      length: 2,
      child: Column(
        children: [
          const TabBar(
            tabs: [
              Tab(text: '我的動漫歌筆記'),
              Tab(text: '高頻句型解說'),
            ],
          ),
          Expanded(
            child: TabBarView(
              children: [
                // TAB A: My Anime Songs
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: SingleChildScrollView(
                            scrollDirection: Axis.horizontal,
                            child: Row(
                              children: _songs
                                  .map(
                                    (s) => Padding(
                                      padding: const EdgeInsets.only(right: 6),
                                      child: ChoiceChip(
                                        label: Text(s.title,
                                            style: const TextStyle(fontSize: 12)),
                                        selected: s.id == _selectedSongId,
                                        onSelected: (_) => setState(() {
                                          _selectedSongId = s.id;
                                          _selectedLine = null;
                                          _lineAnalysis = null;
                                          _quizMode = false;
                                        }),
                                      ),
                                    ),
                                  )
                                  .toList(),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        FilledButton.icon(
                          onPressed: _showAddSongDialog,
                          icon: const Icon(Icons.add, size: 18),
                          label: const Text('新增歌曲', style: TextStyle(fontSize: 12)),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),

                    if (currentSong == null)
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(32),
                          child: Column(
                            children: [
                              const Icon(Icons.music_note, size: 40, color: WashiColors.ai),
                              const SizedBox(height: 8),
                              const Text(
                                '還沒有建立任何動漫歌筆記',
                                style: TextStyle(fontWeight: FontWeight.w600),
                              ),
                              const SizedBox(height: 6),
                              Text(
                                '點右上角「新增歌曲」，貼上 YouTube 連結與一段喜歡的日文歌詞，點擊任一句即可自動解析文法與單字！',
                                textAlign: TextAlign.center,
                                style: TextStyle(fontSize: 12, color: subColor),
                              ),
                            ],
                          ),
                        ),
                      )
                    else ...[
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(currentSong.animeTitle,
                                            style: TextStyle(fontSize: 11, color: subColor)),
                                        Text(
                                          currentSong.title,
                                          style: const TextStyle(
                                            fontSize: 18,
                                            fontWeight: FontWeight.w600,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  IconButton(
                                    onPressed: () async {
                                      final next = _songs
                                          .where((s) => s.id != currentSong!.id)
                                          .toList();
                                      await AnimeSongService.saveSongs(next);
                                      if (!mounted) return;
                                      setState(() {
                                        _songs = next;
                                        _selectedSongId =
                                            next.isNotEmpty ? next.first.id : null;
                                        _selectedLine = null;
                                        _lineAnalysis = null;
                                        _quizMode = false;
                                      });
                                    },
                                    icon: const Icon(Icons.delete_outline,
                                        color: WashiColors.shu),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 10),
                              Wrap(
                                spacing: 8,
                                runSpacing: 8,
                                children: [
                                  if (currentSong.youtubeUrl.isNotEmpty)
                                    OutlinedButton.icon(
                                      onPressed: () =>
                                          _openYoutube(currentSong!.youtubeUrl),
                                      icon: const Icon(Icons.play_circle_outline, size: 18),
                                      label: const Text('在 YouTube 播放原曲'),
                                    ),
                                  FilledButton.icon(
                                    onPressed: () => _quizMode
                                        ? setState(() => _quizMode = false)
                                        : _startQuiz(currentSong!),
                                    icon: Icon(
                                      _quizMode ? Icons.menu_book : Icons.auto_awesome,
                                      size: 18,
                                    ),
                                    label: Text(_quizMode ? '返回歌詞解說' : '歌詞自動出題'),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 14),

                      if (_quizMode && _quizQuestions.isNotEmpty) ...[
                        QuestionCard(
                          question: _quizQuestions[_quizIndex],
                          selectedIndex: _quizAnswers[_quizQuestions[_quizIndex].id],
                          showResult:
                              _quizAnswers.containsKey(_quizQuestions[_quizIndex].id),
                          showFurigana: widget.settings.showFurigana,
                          isBookmarked: widget.stats.bookmarkIds
                              .contains(_quizQuestions[_quizIndex].id),
                          onToggleBookmark: () =>
                              widget.onToggleBookmark(_quizQuestions[_quizIndex].id),
                          tts: widget.tts,
                          speechRate: widget.settings.speechRate,
                          showOptionAudio: widget.settings.showOptionAudio,
                          questionNumber: _quizIndex + 1,
                          totalQuestions: _quizQuestions.length,
                          onSelect: (optIdx) {
                            final q = _quizQuestions[_quizIndex];
                            if (_quizAnswers.containsKey(q.id)) return;
                            setState(() => _quizAnswers[q.id] = optIdx);
                            widget.onAnswer(q, optIdx == q.answerIndex);
                          },
                        ),
                        const SizedBox(height: 12),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            OutlinedButton(
                              onPressed: _quizIndex > 0
                                  ? () => setState(() => _quizIndex--)
                                  : null,
                              child: const Text('上一題'),
                            ),
                            FilledButton(
                              onPressed: _quizIndex < _quizQuestions.length - 1
                                  ? () => setState(() => _quizIndex++)
                                  : null,
                              child: const Text('下一題'),
                            ),
                          ],
                        ),
                      ] else
                        LayoutBuilder(
                          builder: (context, constraints) {
                            final isWide = constraints.maxWidth >= 680;
                            final lines = currentSong!.lyrics
                                .split(RegExp(r'\r?\n'))
                                .map((l) => l.trim())
                                .where((l) => l.isNotEmpty)
                                .toList();

                            final lyricsCard = Card(
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text('點擊任一句歌詞查看解說：',
                                        style: TextStyle(fontSize: 12, color: subColor)),
                                    const SizedBox(height: 8),
                                    ...lines.map((line) {
                                      final active = _selectedLine == line;
                                      return Padding(
                                        padding: const EdgeInsets.only(bottom: 6),
                                        child: ListTile(
                                          dense: true,
                                          selected: active,
                                          shape: RoundedRectangleBorder(
                                            borderRadius: BorderRadius.circular(8),
                                          ),
                                          title: Text(line,
                                              style: const TextStyle(fontSize: 14)),
                                          trailing: IconButton(
                                            icon: const Icon(Icons.volume_up, size: 18),
                                            onPressed: () => _speak(line),
                                          ),
                                          onTap: () async {
                                            setState(() => _selectedLine = line);
                                            final res =
                                                await AnimeSongService.analyzeLine(line);
                                            if (mounted) {
                                              setState(() => _lineAnalysis = res);
                                            }
                                          },
                                        ),
                                      );
                                    }),
                                  ],
                                ),
                              ),
                            );

                            final analysisCard = Card(
                              child: Padding(
                                padding: const EdgeInsets.all(16),
                                child: _selectedLine == null || _lineAnalysis == null
                                    ? Center(
                                        child: Padding(
                                          padding: const EdgeInsets.all(24),
                                          child: Text(
                                            '點選一句歌詞即可展開文法與單字解說',
                                            style: TextStyle(fontSize: 12, color: subColor),
                                          ),
                                        ),
                                      )
                                    : Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            _selectedLine!,
                                            style: const TextStyle(
                                              fontSize: 15,
                                              fontWeight: FontWeight.w600,
                                            ),
                                          ),
                                          const Divider(height: 20),
                                          Text(
                                            '文法／口語表現 (${_lineAnalysis!.grammars.length})',
                                            style: const TextStyle(
                                              fontSize: 12,
                                              fontWeight: FontWeight.w600,
                                              color: WashiColors.ai,
                                            ),
                                          ),
                                          const SizedBox(height: 6),
                                          if (_lineAnalysis!.grammars.isEmpty)
                                            Text('此句未偵測到特定複合口語句型',
                                                style: TextStyle(
                                                    fontSize: 12, color: subColor))
                                          else
                                            ..._lineAnalysis!.grammars.map(
                                              (g) => Padding(
                                                padding: const EdgeInsets.only(bottom: 8),
                                                child: Text(
                                                  '【${g.level.code}】${g.pattern}${g.spokenForm != null ? ' (${g.spokenForm})' : ''}\n${g.meaning}：${g.explanation}',
                                                  style: const TextStyle(
                                                      fontSize: 12, height: 1.5),
                                                ),
                                              ),
                                            ),
                                          const SizedBox(height: 10),
                                          Text(
                                            '偵測到的 JLPT 單字 (${_lineAnalysis!.vocabs.length})',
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
                                            children: _lineAnalysis!.vocabs
                                                .map(
                                                  (v) => ActionChip(
                                                    avatar: const Icon(Icons.volume_up,
                                                        size: 14),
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
                                      ),
                              ),
                            );

                            if (isWide) {
                              return Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Expanded(child: lyricsCard),
                                  const SizedBox(width: 16),
                                  Expanded(child: analysisCard),
                                ],
                              );
                            }
                            return Column(
                              children: [
                                lyricsCard,
                                const SizedBox(height: 12),
                                analysisCard,
                              ],
                            );
                          },
                        ),
                    ],
                  ],
                ),

                // TAB C: High-Frequency Anime Song Grammar Patterns
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: AnimeSongService.patterns.length,
                  itemBuilder: (context, idx) {
                    final item = AnimeSongService.patterns[idx];
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Expanded(
                                  child: Wrap(
                                    spacing: 8,
                                    crossAxisAlignment: WrapCrossAlignment.center,
                                    children: [
                                      Container(
                                        padding: const EdgeInsets.symmetric(
                                            horizontal: 8, vertical: 2),
                                        decoration: BoxDecoration(
                                          color: WashiColors.ai,
                                          borderRadius: BorderRadius.circular(6),
                                        ),
                                        child: Text(
                                          item.level.code,
                                          style: const TextStyle(
                                              color: Colors.white, fontSize: 11),
                                        ),
                                      ),
                                      Text(
                                        item.pattern,
                                        style: const TextStyle(
                                          fontSize: 16,
                                          fontWeight: FontWeight.w600,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                IconButton(
                                  onPressed: () => _speak(item.exampleAudio),
                                  icon: const Icon(Icons.volume_up, size: 20),
                                ),
                              ],
                            ),
                            if (item.spokenForm != null)
                              Padding(
                                padding: const EdgeInsets.only(top: 4),
                                child: Text(
                                  item.spokenForm!,
                                  style: const TextStyle(
                                      fontSize: 12, color: WashiColors.matcha),
                                ),
                              ),
                            const SizedBox(height: 4),
                            Text(
                              '意思：${item.meaning}',
                              style: const TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: WashiColors.ai),
                            ),
                            const SizedBox(height: 8),
                            Container(
                              width: double.infinity,
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: isDark ? WashiColors.darkMuted : WashiColors.washi,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: RubyText(
                                text: item.example,
                                showFurigana: widget.settings.showFurigana,
                                fontSize: 15,
                              ),
                            ),
                            const SizedBox(height: 8),
                            Text(
                              item.explanation,
                              style: TextStyle(fontSize: 12, color: subColor, height: 1.5),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
