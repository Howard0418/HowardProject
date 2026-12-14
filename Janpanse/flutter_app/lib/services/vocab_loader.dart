import 'dart:convert';
import 'package:flutter/services.dart' show rootBundle;
import '../models/jlpt_models.dart';

class RawVocabEntry {
  final JlptLevel level;
  final String expr;
  final String reading;
  final String meaning;

  const RawVocabEntry({
    required this.level,
    required this.expr,
    required this.reading,
    required this.meaning,
  });
}

class VocabLoader {
  static List<RawVocabEntry>? _cachedVocab;

  static Future<List<RawVocabEntry>> loadRawVocab() async {
    if (_cachedVocab != null) return _cachedVocab!;
    final raw = await rootBundle.loadString('assets/data/jlpt-vocab.json');
    final list = jsonDecode(raw) as List<dynamic>;
    _cachedVocab = list.map((item) {
      final arr = item as List<dynamic>;
      return RawVocabEntry(
        level: JlptLevelExt.fromString(arr[0].toString()),
        expr: arr[1].toString(),
        reading: arr[2].toString(),
        meaning: arr[3].toString(),
      );
    }).toList();
    return _cachedVocab!;
  }

  static Future<List<JlptQuestion>> loadAllQuestions() async {
    final curatedRaw = await rootBundle.loadString('assets/data/curated-questions.json');
    final curatedList = (jsonDecode(curatedRaw) as List<dynamic>)
        .map((e) => JlptQuestion.fromJson(e as Map<String, dynamic>))
        .toList();

    final tuples = await loadRawVocab();
    final byLevel = <JlptLevel, List<RawVocabEntry>>{
      for (final lvl in JlptLevel.values) lvl: [],
    };
    final levelIdxMap = <int, int>{};

    for (var i = 0; i < tuples.length; i++) {
      final t = tuples[i];
      levelIdxMap[i] = byLevel[t.level]!.length;
      byLevel[t.level]!.add(t);
    }

    final generated = <JlptQuestion>[];
    for (var i = 0; i < tuples.length; i++) {
      final item = tuples[i];
      final pool = byLevel[item.level]!;
      final poolIdx = levelIdxMap[i] ?? 0;
      if (pool.length < 4) continue;

      // 1. Kanji Reading
      final rDistractors = _pickDistractors(
        pool,
        poolIdx,
        17,
        (t) => t.reading,
        (t, val) => val != item.reading,
      );
      if (rDistractors.length == 3) {
        final ansIdx = i % 4;
        final opts = List<String>.from(rDistractors)..insert(ansIdx, item.reading);
        generated.add(
          JlptQuestion(
            id: 'open-${item.level.name}-r-$i',
            level: item.level,
            category: QuestionCategory.vocab,
            subtype: QuestionSubtype.kanjiReading,
            prompt: '「[[${item.expr}]]」の{読|よ}み{方|かた}はどれですか。',
            options: opts,
            answerIndex: ansIdx,
            audioText: item.expr,
            keyPoint: '${item.expr}（${item.reading}）',
            explanation: '「${item.expr}」讀作「${item.reading}」，釋義：${item.meaning}。',
          ),
        );
      }

      // 2. Kanji Writing (exclude homophones)
      final wDistractors = _pickDistractors(
        pool,
        poolIdx,
        23,
        (t) => t.expr,
        (t, val) => val != item.expr && t.reading != item.reading,
      );
      if (wDistractors.length == 3) {
        final ansIdx = (i + 1) % 4;
        final opts = List<String>.from(wDistractors)..insert(ansIdx, item.expr);
        generated.add(
          JlptQuestion(
            id: 'open-${item.level.name}-w-$i',
            level: item.level,
            category: QuestionCategory.vocab,
            subtype: QuestionSubtype.kanjiWriting,
            prompt: '「[[${item.reading}]]」（${item.meaning}）の{漢字|かんじ}はどれですか。',
            options: opts,
            answerIndex: ansIdx,
            audioText: item.expr,
            keyPoint: '${item.expr}（${item.reading}）',
            explanation: '讀音為「${item.reading}」（${item.meaning}）的漢字寫法為「${item.expr}」。',
          ),
        );
      }

      // 3. Meaning Match
      final mDistractors = _pickDistractors(
        pool,
        poolIdx,
        31,
        (t) => t.meaning,
        (t, val) => val != item.meaning,
      );
      if (mDistractors.length == 3) {
        final ansIdx = (i + 2) % 4;
        final opts = List<String>.from(mDistractors)..insert(ansIdx, item.meaning);
        generated.add(
          JlptQuestion(
            id: 'open-${item.level.name}-m-$i',
            level: item.level,
            category: QuestionCategory.vocab,
            subtype: QuestionSubtype.vocabUsage,
            prompt: '「{${item.expr}|${item.reading}}」の{意味|いみ}として{正|ただ}しいものはどれですか。',
            options: opts,
            answerIndex: ansIdx,
            audioText: item.expr,
            keyPoint: '${item.expr}（${item.reading}）',
            explanation: '「${item.expr}（${item.reading}）」的意思為：${item.meaning}。',
          ),
        );
      }
    }

    return [...curatedList, ...generated];
  }

  static List<String> _pickDistractors(
    List<RawVocabEntry> pool,
    int startIdx,
    int stride,
    String Function(RawVocabEntry) extract,
    bool Function(RawVocabEntry, String) isValid,
  ) {
    final picked = <String>[];
    var step = 1;
    while (picked.length < 3 && step < pool.length) {
      final cand = pool[(startIdx + step * stride) % pool.length];
      final val = extract(cand);
      if (isValid(cand, val) && !picked.contains(val)) {
        picked.add(val);
      }
      step++;
    }
    return picked;
  }
}
