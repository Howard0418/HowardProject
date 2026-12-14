import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:xml/xml.dart';
import '../models/jlpt_models.dart';
import 'vocab_loader.dart';

class AnimeGrammarPattern {
  final String id;
  final String pattern;
  final String? spokenForm;
  final JlptLevel level;
  final String meaning;
  final String example;
  final String exampleAudio;
  final String explanation;
  final List<String> match;

  const AnimeGrammarPattern({
    required this.id,
    required this.pattern,
    this.spokenForm,
    required this.level,
    required this.meaning,
    required this.example,
    required this.exampleAudio,
    required this.explanation,
    required this.match,
  });
}

class SavedAnimeSong {
  final String id;
  final String title;
  final String animeTitle;
  final String youtubeUrl;
  final String lyrics;
  final int createdAt;

  const SavedAnimeSong({
    required this.id,
    required this.title,
    required this.animeTitle,
    required this.youtubeUrl,
    required this.lyrics,
    required this.createdAt,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'animeTitle': animeTitle,
        'youtubeUrl': youtubeUrl,
        'lyrics': lyrics,
        'createdAt': createdAt,
      };

  factory SavedAnimeSong.fromJson(Map<String, dynamic> json) => SavedAnimeSong(
        id: json['id'] as String,
        title: json['title'] as String,
        animeTitle: json['animeTitle'] as String? ?? '動漫歌曲',
        youtubeUrl: json['youtubeUrl'] as String? ?? '',
        lyrics: json['lyrics'] as String? ?? '',
        createdAt: (json['createdAt'] as num?)?.toInt() ?? 0,
      );
}

class LyricAnalysis {
  final List<RawVocabEntry> vocabs;
  final List<AnimeGrammarPattern> grammars;

  const LyricAnalysis({required this.vocabs, required this.grammars});
}

class YoutubeFetchResult {
  final String title;
  final String author;
  final String? lyrics;
  final String notice;

  const YoutubeFetchResult({
    required this.title,
    required this.author,
    this.lyrics,
    required this.notice,
  });
}

class AnimeSongService {
  static const _songsKey = 'kotonoha_jlpt_anime_songs_v1';

  static const patterns = <AnimeGrammarPattern>[
    AnimeGrammarPattern(
      id: 'ag-teru',
      pattern: '〜てる／〜てた',
      spokenForm: '原形：〜ている／〜ていた',
      level: JlptLevel.n5,
      meaning: '正在…／一直…著',
      example: '{君|きみ}のことをずっと{待|ま}ってるよ。',
      exampleAudio: '君のことをずっと待ってるよ。',
      explanation: '動漫歌最常見的口語省略！把「ている」裡的「い」省掉變成「てる」，唱起來更流暢。',
      match: ['てる', 'てた', 'でる', 'でた'],
    ),
    AnimeGrammarPattern(
      id: 'ag-chau',
      pattern: '〜ちゃう／〜じゃう',
      spokenForm: '原形：〜てしまう／〜でしまう',
      level: JlptLevel.n4,
      meaning: '不小心…／徹底…完了',
      example: '{涙|なみだ}がこぼれちゃう{前|まえ}に{走|はし}り{出|だ}す。',
      exampleAudio: '涙がこぼれちゃう前に走り出す。',
      explanation: '「てしまう」的口語縮約形，常用來表達「忍不住…、不知不覺就…、遺憾地…」。',
      match: ['ちゃう', 'ちゃった', 'じゃう', 'じゃった', 'てしまう', 'てしまった'],
    ),
    AnimeGrammarPattern(
      id: 'ag-nakucha',
      pattern: '〜なくちゃ／〜なきゃ',
      spokenForm: '原形：〜なくては（ならない）／〜なければ',
      level: JlptLevel.n4,
      meaning: '必須…、非得…不可',
      example: 'もう{前|まえ}を{向|む}いて{歩|ある}かなくちゃ。',
      exampleAudio: 'もう前を向いて歩かなくちゃ。',
      explanation: '歌詞常省略後方的「ならない／いけない」，直接表達內心的決心或催促自己。',
      match: ['なくちゃ', 'なきゃ', 'なくては', 'なければ'],
    ),
    AnimeGrammarPattern(
      id: 'ag-tatoe',
      pattern: 'たとえ〜ても',
      level: JlptLevel.n3,
      meaning: '就算…也…、即使…也…',
      example: 'たとえ{世界|せかい}が{変|か}わっても、この{約束|やくそく}は{忘|わす}れない。',
      exampleAudio: 'たとえ世界が変わっても、この約束は忘れない。',
      explanation: '熱血與抒情動漫歌的招牌句型！「たとえ」放在句首加強假設語氣。',
      match: ['たとえ', 'ても', 'でも'],
    ),
    AnimeGrammarPattern(
      id: 'ag-youni',
      pattern: '〜ように（祈願・比喻）',
      level: JlptLevel.n4,
      meaning: '希望…／為了能夠…／宛如…',
      example: '{明日|あした}も{笑顔|えがお}でいられるように。',
      exampleAudio: '明日も笑顔でいられるように。',
      explanation: '放句尾省略「祈る」時表祈願；「〜のように」則表比喻「像…一樣」。',
      match: ['ように', 'ような', 'みたいに'],
    ),
    AnimeGrammarPattern(
      id: 'ag-naide',
      pattern: '〜ないで／〜ずに',
      level: JlptLevel.n5,
      meaning: '請不要…／沒有做…就…',
      example: '{一人|ひとり}で{泣|な}かないで、{手|て}を{伸|の}ばして。',
      exampleAudio: '一人で泣かないで、手を伸ばして。',
      explanation: '「ないで（ください）」在歌詞常省略「ください」，表達溫柔的請求「別…」。',
      match: ['ないで', 'ずに'],
    ),
    AnimeGrammarPattern(
      id: 'ag-nante',
      pattern: '〜なんて',
      level: JlptLevel.n3,
      meaning: '…之類的／竟然…',
      example: 'あきらめるなんて、まだ{早|はや}すぎるよ。',
      exampleAudio: 'あきらめるなんて、まだ早すぎるよ。',
      explanation: '帶有驚訝或強烈情緒的口語用法，相當於「など／とは」。',
      match: ['なんて', 'なんか'],
    ),
    AnimeGrammarPattern(
      id: 'ag-hazu',
      pattern: '〜はずだ／〜はずがない',
      level: JlptLevel.n4,
      meaning: '應該…／不可能…',
      example: 'きっと{届|とど}くはずだと{信|しん}じてる。',
      exampleAudio: 'きっと届くはずだと信じてる。',
      explanation: '表示根據信念或推論「理應如此」，搭配「きっと（一定）」出現率極高。',
      match: ['はず', '筈'],
    ),
    AnimeGrammarPattern(
      id: 'ag-mama',
      pattern: '〜まま（で）',
      level: JlptLevel.n4,
      meaning: '就這樣維持著…的狀態',
      example: 'あの{日|ひ}のまま、{時間|じかん}が{止|と}まればいいのに。',
      exampleAudio: 'あの日のまま、時間が止まればいいのに。',
      explanation: '接在「動詞た形／名詞＋の」後面，表示保持原狀不變。',
      match: ['まま'],
    ),
    AnimeGrammarPattern(
      id: 'ag-dake',
      pattern: '〜だけ／〜ばかり',
      level: JlptLevel.n4,
      meaning: '只有…／淨是…、光會…',
      example: '{強|つよ}がるばかりで、{本音|ほんね}が{言|い}えない。',
      exampleAudio: '強がるばかりで、本音が言えない。',
      explanation: '「だけ」表示限定；「ばかり」表示「滿腦子都是…、一味地…」。',
      match: ['だけ', 'ばかり', 'ばっかり'],
    ),
    AnimeGrammarPattern(
      id: 'ag-noni',
      pattern: '〜のに',
      level: JlptLevel.n4,
      meaning: '明明…卻…／要是…就好了',
      example: 'そばにいるのに、{遠|とお}く{感|かん}じる。',
      exampleAudio: 'そばにいるのに、遠く感じる。',
      explanation: '表達與期待相反的遺憾；「〜ばいいのに」表示「要是…就好了」。',
      match: ['のに'],
    ),
    AnimeGrammarPattern(
      id: 'ag-kitto',
      pattern: 'きっと／ずっと／もう',
      level: JlptLevel.n5,
      meaning: '一定／一直／已經',
      example: 'ずっと{探|さが}してた{光|ひかり}を、きっと{見|み}つける。',
      exampleAudio: 'ずっと探してた光を、きっと見つける。',
      explanation: '動漫歌三大高頻副詞：「きっと（一定）」、「ずっと（一直）」、「もう（已經／再也）」。',
      match: ['きっと', 'ずっと', 'もう'],
    ),
    AnimeGrammarPattern(
      id: 'ag-pronoun',
      pattern: '僕（ぼく）／俺（おれ）／君（きみ）',
      level: JlptLevel.n5,
      meaning: '歌詞人稱語氣差異',
      example: '{僕|ぼく}と{君|きみ}で{描|えが}く{未来|みらい}の{地図|ちず}。',
      exampleAudio: '僕と君で描く未来の地図。',
      explanation: '日文歌詞中女性歌手也常唱「僕」表達純粹少年感；「君」則是歌詞最常用來稱呼「你」的詩意說法。',
      match: ['僕', 'ぼく', '俺', 'おれ', '君', 'きみ'],
    ),
  ];

  static String? extractYoutubeId(String url) {
    final trimmed = url.trim();
    if (trimmed.isEmpty) return null;
    final regexes = [
      RegExp(
          r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/shorts/)([A-Za-z0-9_-]{11})'),
      RegExp(r'^([A-Za-z0-9_-]{11})$'),
    ];
    for (final r in regexes) {
      final m = r.firstMatch(trimmed);
      if (m != null) return m.group(1);
    }
    return null;
  }

  static Future<YoutubeFetchResult> fetchYoutubeSongInfo(String url) async {
    final videoId = extractYoutubeId(url);
    if (videoId == null) {
      throw Exception('YouTube 連結格式不正確，請貼上完整的 youtube.com 或 youtu.be 網址。');
    }

    var title = '';
    var author = '';

    try {
      final oembedUri = Uri.parse(
        'https://www.youtube.com/oembed?url=${Uri.encodeComponent('https://www.youtube.com/watch?v=$videoId')}&format=json',
      );
      final oembedRes = await http.get(oembedUri).timeout(const Duration(seconds: 10));
      if (oembedRes.statusCode == 200) {
        final data = jsonDecode(utf8.decode(oembedRes.bodyBytes, allowMalformed: true))
            as Map<String, dynamic>;
        title = (data['title'] as String? ?? '').trim();
        author = (data['author_name'] as String? ?? '').trim();
      }
    } catch (_) {}

    String? lyrics;
    try {
      final watchUri = Uri.parse('https://www.youtube.com/watch?v=$videoId&hl=ja');
      final watchRes = await http.get(
        watchUri,
        headers: {'Accept-Language': 'ja-JP,ja;q=0.9'},
      ).timeout(const Duration(seconds: 10));
      if (watchRes.statusCode == 200) {
        final watchHtml = utf8.decode(watchRes.bodyBytes, allowMalformed: true);
        final capMatch =
            RegExp(r'"captionTracks":(\[[\s\S]*?\])').firstMatch(watchHtml);
        if (capMatch != null) {
          final tracks = jsonDecode(capMatch.group(1)!) as List<dynamic>;
          String? baseUrl;
          for (final t in tracks) {
            final map = t as Map<String, dynamic>;
            final lang = (map['languageCode'] as String? ?? '').toLowerCase();
            if (lang.startsWith('ja') && map['baseUrl'] is String) {
              baseUrl = map['baseUrl'] as String;
              break;
            }
          }
          if (baseUrl != null) {
            final timedRes = await http
                .get(Uri.parse(baseUrl))
                .timeout(const Duration(seconds: 10));
            if (timedRes.statusCode == 200) {
              final doc = XmlDocument.parse(
                utf8.decode(timedRes.bodyBytes, allowMalformed: true),
              );
              final lines = doc
                  .findAllElements('text')
                  .map((el) => el.innerText.replaceAll(RegExp(r'\s+'), ' ').trim())
                  .where((l) => l.isNotEmpty)
                  .toList();
              if (lines.isNotEmpty) {
                lyrics = lines.join('\n');
              }
            }
          }
        }
      }
    } catch (_) {}

    if (title.isEmpty && lyrics == null) {
      throw Exception('無法連線取得 YouTube 資訊，請確認網址有效且網路連線正常。');
    }

    return YoutubeFetchResult(
      title: title,
      author: author,
      lyrics: lyrics,
      notice: lyrics != null
          ? '已自動抓到歌名與日文 CC 字幕！可直接按「儲存」開始解析。'
          : '已抓到歌名，但此影片未提供公開日文 CC 字幕；可點「搜尋日文歌詞」貼上即可解析。',
    );
  }

  static Future<List<SavedAnimeSong>> loadSongs() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_songsKey);
    if (raw == null) return [];
    try {
      final list = jsonDecode(raw) as List<dynamic>;
      return list
          .map((e) => SavedAnimeSong.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }

  static Future<void> saveSongs(List<SavedAnimeSong> songs) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_songsKey, jsonEncode(songs.map((e) => e.toJson()).toList()));
  }

  static Future<LyricAnalysis> analyzeLine(String text) async {
    final tuples = await VocabLoader.loadRawVocab();
    final seen = <String>{};
    final vocabs = <RawVocabEntry>[];

    for (final v in tuples) {
      if (v.expr.length < 2 || seen.contains(v.expr)) continue;
      if (text.contains(v.expr)) {
        seen.add(v.expr);
        vocabs.add(v);
        if (vocabs.length >= 18) break;
      }
    }

    final grammars = patterns
        .where((g) => g.match.any((m) => text.contains(m)))
        .toList();

    return LyricAnalysis(vocabs: vocabs, grammars: grammars);
  }

  static Future<List<JlptQuestion>> generateQuestionsFromSong(
    SavedAnimeSong song,
  ) async {
    final lines = song.lyrics
        .split(RegExp(r'\r?\n'))
        .map((l) => l.trim())
        .where((l) => l.length >= 4)
        .toList();
    if (lines.isEmpty) return [];

    final tuples = await VocabLoader.loadRawVocab();
    final kanjiWords = tuples.where((v) => v.expr.length >= 2).toList();
    final byLevel = <JlptLevel, List<RawVocabEntry>>{
      for (final lvl in JlptLevel.values) lvl: [],
    };
    for (final v in tuples) {
      byLevel[v.level]!.add(v);
    }

    final questions = <JlptQuestion>[];
    final used = <String>{};

    for (var i = 0; i < lines.length; i++) {
      final line = lines[i];
      RawVocabEntry? matched;
      for (final w in kanjiWords) {
        if (!used.contains(w.expr) && line.contains(w.expr)) {
          matched = w;
          break;
        }
      }
      if (matched == null) continue;
      used.add(matched.expr);

      final pool = byLevel[matched.level]!.length >= 4
          ? byLevel[matched.level]!
          : tuples;

      final rDist = <String>[];
      var k = 1;
      while (rDist.length < 3 && k < pool.length) {
        final cand = pool[(i * 11 + k * 17) % pool.length].reading;
        if (cand != matched.reading && !rDist.contains(cand)) rDist.add(cand);
        k++;
      }
      if (rDist.length == 3) {
        final ansIdx = i % 4;
        final opts = List<String>.from(rDist)..insert(ansIdx, matched.reading);
        questions.add(
          JlptQuestion(
            id: 'song-kr-${song.id}-$i',
            level: matched.level,
            category: QuestionCategory.vocab,
            subtype: QuestionSubtype.kanjiReading,
            prompt: line.replaceFirst(matched.expr, '[[${matched.expr}]]'),
            options: opts,
            answerIndex: ansIdx,
            audioText: line,
            keyPoint: '歌詞單字｜${matched.expr}（${matched.reading}）',
            explanation:
                '出自《${song.title}》歌詞：「${matched.expr}」讀作「${matched.reading}」（釋義：${matched.meaning}）。',
          ),
        );
      }

      final wDist = <String>[];
      var m = 1;
      while (wDist.length < 3 && m < pool.length) {
        final cand = pool[(i * 13 + m * 23) % pool.length].expr;
        if (cand != matched.expr && !wDist.contains(cand)) wDist.add(cand);
        m++;
      }
      if (wDist.length == 3) {
        final ansIdx = (i + 1) % 4;
        final opts = List<String>.from(wDist)..insert(ansIdx, matched.expr);
        questions.add(
          JlptQuestion(
            id: 'song-vc-${song.id}-$i',
            level: matched.level,
            category: QuestionCategory.vocab,
            subtype: QuestionSubtype.vocabContext,
            prompt: line.replaceFirst(matched.expr, '＿＿＿'),
            options: opts,
            answerIndex: ansIdx,
            audioText: line,
            keyPoint: '歌詞填空｜${matched.expr}（${matched.reading}）',
            explanation:
                '出自《${song.title}》原句：「$line」，空格處為「${matched.expr}（${matched.reading}，${matched.meaning}）」。',
          ),
        );
      }

      if (questions.length >= 20) break;
    }

    return questions;
  }
}
