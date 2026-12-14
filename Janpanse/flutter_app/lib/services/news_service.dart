import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:xml/xml.dart';
import '../models/jlpt_models.dart';
import 'vocab_loader.dart';

class NewsArticle {
  final String id;
  final String title;
  final String description;
  final String link;
  final String pubDate;
  final String categoryLabel;

  const NewsArticle({
    required this.id,
    required this.title,
    required this.description,
    required this.link,
    required this.pubDate,
    required this.categoryLabel,
  });
}

class NewsGrammarHit {
  final String pattern;
  final JlptLevel level;
  final String meaning;
  final String explanation;

  const NewsGrammarHit({
    required this.pattern,
    required this.level,
    required this.meaning,
    required this.explanation,
  });
}

class NewsAnalysis {
  final List<RawVocabEntry> vocabs;
  final List<NewsGrammarHit> grammars;

  const NewsAnalysis({required this.vocabs, required this.grammars});
}

class NewsService {
  static const categories = [
    ('cat0.xml', '主要新聞'),
    ('cat1.xml', '社會'),
    ('cat3.xml', '科學・文化'),
    ('cat4.xml', '政治'),
    ('cat5.xml', '經濟'),
    ('cat6.xml', '國際'),
  ];

  static const _grammarPatterns = [
    (
      ['見込み'],
      '〜見込みだ／見込みです',
      JlptLevel.n2,
      '預計將會…、預料…',
      '新聞最常見的推測結尾，表示根據目前情勢預估未來的發展。',
    ),
    (
      ['おそれ'],
      '〜おそれがある',
      JlptLevel.n2,
      '恐怕有…的風險',
      '用於預測可能發生不好的結果，常見於防災與警戒報導。',
    ),
    (
      ['としています', 'としている'],
      '〜としている',
      JlptLevel.n2,
      '表示…、認為…',
      '新聞轉述官方、機構或相關人士立場時常用「〜としています」。',
    ),
    (
      ['呼びかけています', '呼びかけ'],
      '〜を呼びかける',
      JlptLevel.n3,
      '呼籲大家…',
      '表示政府、警察或氣象單位向民眾發出提醒或呼籲採取行動。',
    ),
    (
      ['ということです', 'ということだ'],
      '〜ということだ',
      JlptLevel.n3,
      '據說…、也就是說…',
      '新聞轉述他人說法或調查結果時的常用句尾。',
    ),
    (
      ['によって', 'により', 'による'],
      '〜によって／により',
      JlptLevel.n3,
      '由於…、根據…、藉由…',
      '「により」為書面用法，常表示原因或手段依據。',
    ),
    (
      ['について'],
      '〜について',
      JlptLevel.n4,
      '關於…',
      '接在名詞後，指出討論、調查或報導的主題對象。',
    ),
    (
      ['に対して', 'に対し'],
      '〜に対して／に対し',
      JlptLevel.n3,
      '針對…、對…',
      '表示動作或態度的對象，新聞常用書面簡體「〜に対し」。',
    ),
    (
      ['ため'],
      '〜ため（に）',
      JlptLevel.n4,
      '因為…／為了…',
      '前接普通形或「名詞＋の」，可表示原因理由或目的。',
    ),
    (
      ['一方で', '一方'],
      '〜一方（で）',
      JlptLevel.n2,
      '另一方面…',
      '用來對比同一件事的兩個面向。',
    ),
    (
      ['に向けて', 'に向け'],
      '〜に向けて',
      JlptLevel.n2,
      '朝向…、為了迎接…',
      '表示以某個目標或時間點為方向進行準備。',
    ),
    (
      ['をめぐって', 'をめぐり'],
      '〜をめぐって／をめぐり',
      JlptLevel.n2,
      '圍繞著…（討論／爭議）',
      '政治或社會新聞高頻句型，表示各方針對焦點問題進行討論。',
    ),
    (
      ['ています', 'ていて'],
      '〜ている',
      JlptLevel.n5,
      '正在…／處於…狀態',
      '表示動作正在持續進行或動作後留下的持續狀態。',
    ),
    (
      ['てください'],
      '〜てください',
      JlptLevel.n5,
      '請…',
      '動詞て形接「ください」，新聞中常於防災提醒時請民眾注意安全。',
    ),
  ];

  static Future<List<NewsArticle>> fetchNhkNews(String catFile) async {
    final uri = Uri.parse('https://www3.nhk.or.jp/rss/news/$catFile');
    final res = await http.get(uri).timeout(const Duration(seconds: 12));
    if (res.statusCode != 200) {
      throw Exception('無法取得 NHK 新聞 (HTTP ${res.statusCode})');
    }

    final xmlText = utf8.decode(res.bodyBytes, allowMalformed: true);
    final doc = XmlDocument.parse(xmlText);
    final items = doc.findAllElements('item').toList();
    if (items.isEmpty) {
      throw Exception('目前未取得任何新聞項目，請稍後再試');
    }

    final catLabel = categories
        .firstWhere((c) => c.$1 == catFile, orElse: () => (catFile, 'NHK 新聞'))
        .$2;

    return items.asMap().entries.map((entry) {
      final idx = entry.key;
      final el = entry.value;
      final title = el.getElement('title')?.innerText.trim() ?? '';
      final desc = el.getElement('description')?.innerText.trim() ?? '';
      final link = el.getElement('link')?.innerText.trim() ?? '';
      final pubDate = el.getElement('pubDate')?.innerText.trim() ?? '';
      return NewsArticle(
        id: 'nhk-$catFile-$idx',
        title: title,
        description: desc,
        link: link,
        pubDate: pubDate,
        categoryLabel: catLabel,
      );
    }).where((a) => a.title.isNotEmpty && a.description.isNotEmpty).toList();
  }

  static Future<NewsAnalysis> analyzeArticle(NewsArticle art) async {
    final fullText = '${art.title}。${art.description}';
    final tuples = await VocabLoader.loadRawVocab();
    final seen = <String>{};
    final vocabs = <RawVocabEntry>[];

    for (final v in tuples) {
      if (v.expr.length < 2 || seen.contains(v.expr)) continue;
      if (fullText.contains(v.expr)) {
        seen.add(v.expr);
        vocabs.add(v);
        if (vocabs.length >= 16) break;
      }
    }

    final grammars = <NewsGrammarHit>[];
    for (final g in _grammarPatterns) {
      if (g.$1.any((m) => fullText.contains(m))) {
        grammars.add(
          NewsGrammarHit(
            pattern: g.$2,
            level: g.$3,
            meaning: g.$4,
            explanation: g.$5,
          ),
        );
      }
    }

    return NewsAnalysis(vocabs: vocabs, grammars: grammars);
  }

  static Future<List<JlptQuestion>> generateQuestions(
    List<NewsArticle> articles,
  ) async {
    if (articles.isEmpty) return [];
    final tuples = await VocabLoader.loadRawVocab();
    final kanjiWords = tuples.where((v) => v.expr.length >= 2).toList();
    final byLevel = <JlptLevel, List<RawVocabEntry>>{
      for (final lvl in JlptLevel.values) lvl: [],
    };
    for (final v in tuples) {
      byLevel[v.level]!.add(v);
    }

    final generated = <JlptQuestion>[];
    for (var aIdx = 0; aIdx < articles.length; aIdx++) {
      final art = articles[aIdx];
      final sentences = art.description
          .split('。')
          .map((s) => s.trim())
          .where((s) => s.length >= 12)
          .toList();

      if (articles.length >= 4) {
        final otherTitles = <String>[];
        var step = 1;
        while (otherTitles.length < 3 && step < articles.length) {
          final cand = articles[(aIdx + step) % articles.length].title;
          if (cand != art.title && !otherTitles.contains(cand)) {
            otherTitles.add(cand);
          }
          step++;
        }
        if (otherTitles.length == 3) {
          final ansIdx = aIdx % 4;
          final opts = List<String>.from(otherTitles)..insert(ansIdx, art.title);
          generated.add(
            JlptQuestion(
              id: 'news-read-${art.id}',
              level: JlptLevel.n2,
              category: QuestionCategory.reading,
              subtype: QuestionSubtype.readingShort,
              passage: art.description,
              prompt: 'このニュースの{内容|ないよう}に{最|もっと}も{合|あ}うタイトルはどれですか。',
              options: opts,
              answerIndex: ansIdx,
              audioText: art.description,
              keyPoint: 'NHK ${art.categoryLabel}｜時事讀解',
              explanation: '這篇新聞的標題為「${art.title}」。內文主要說明：${art.description}',
            ),
          );

          generated.add(
            JlptQuestion(
              id: 'news-listen-${art.id}',
              level: JlptLevel.n2,
              category: QuestionCategory.reading,
              subtype: QuestionSubtype.listeningComprehension,
              prompt: '音声を聞いて、ニュースのテーマとして最も適切なものを選びなさい。',
              options: opts,
              answerIndex: ansIdx,
              audioText: art.description,
              keyPoint: 'NHK ${art.categoryLabel}｜時事聽解',
              explanation: '新聞原文：「${art.description}」\n對應主題為「${art.title}」。',
            ),
          );
        }
      }

      if (sentences.isNotEmpty && tuples.length >= 20) {
        final first = sentences.first;
        RawVocabEntry? matched;
        for (final w in kanjiWords) {
          if (first.contains(w.expr)) {
            matched = w;
            break;
          }
        }
        if (matched != null) {
          final pool = byLevel[matched.level]!.length >= 4
              ? byLevel[matched.level]!
              : tuples;

          final rDist = <String>[];
          var k = 1;
          while (rDist.length < 3 && k < pool.length) {
            final cand = pool[(aIdx * 13 + k * 19) % pool.length].reading;
            if (cand != matched.reading && !rDist.contains(cand)) {
              rDist.add(cand);
            }
            k++;
          }
          if (rDist.length == 3) {
            final ansIdx = aIdx % 4;
            final opts = List<String>.from(rDist)..insert(ansIdx, matched.reading);
            generated.add(
              JlptQuestion(
                id: 'news-kr-${art.id}',
                level: matched.level,
                category: QuestionCategory.vocab,
                subtype: QuestionSubtype.kanjiReading,
                prompt: '${first.replaceFirst(matched.expr, '[[${matched.expr}]]')}。',
                options: opts,
                answerIndex: ansIdx,
                audioText: '$first。',
                keyPoint: '${matched.expr}（${matched.reading}）',
                explanation:
                    '新聞原句中的「${matched.expr}」讀作「${matched.reading}」（釋義：${matched.meaning}）。',
              ),
            );
          }

          final wDist = <String>[];
          var m = 1;
          while (wDist.length < 3 && m < pool.length) {
            final cand = pool[(aIdx * 17 + m * 23) % pool.length].expr;
            if (cand != matched.expr && !wDist.contains(cand)) {
              wDist.add(cand);
            }
            m++;
          }
          if (wDist.length == 3) {
            final ansIdx = (aIdx + 1) % 4;
            final opts = List<String>.from(wDist)..insert(ansIdx, matched.expr);
            generated.add(
              JlptQuestion(
                id: 'news-vc-${art.id}',
                level: matched.level,
                category: QuestionCategory.vocab,
                subtype: QuestionSubtype.vocabContext,
                prompt: '${first.replaceFirst(matched.expr, '＿＿＿')}。',
                options: opts,
                answerIndex: ansIdx,
                audioText: '$first。',
                keyPoint: '文脈填空｜${matched.expr}（${matched.reading}）',
                explanation:
                    '依新聞語境此處應填入「${matched.expr}（${matched.reading}，${matched.meaning}）」。',
              ),
            );
          }
        }
      }
    }
    return generated;
  }
}
