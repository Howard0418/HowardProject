enum JlptLevel { n5, n4, n3, n2, n1 }

extension JlptLevelExt on JlptLevel {
  String get code => name.toUpperCase();

  String get desc => switch (this) {
        JlptLevel.n5 => '基礎入門',
        JlptLevel.n4 => '日常會話',
        JlptLevel.n3 => '進階銜接',
        JlptLevel.n2 => '商務閱讀',
        JlptLevel.n1 => '高階精通',
      };

  static JlptLevel fromString(String value) {
    switch (value.toUpperCase()) {
      case 'N5':
        return JlptLevel.n5;
      case 'N4':
        return JlptLevel.n4;
      case 'N3':
        return JlptLevel.n3;
      case 'N2':
        return JlptLevel.n2;
      case 'N1':
        return JlptLevel.n1;
      default:
        return JlptLevel.n5;
    }
  }
}

enum QuestionCategory { vocab, grammar, reading }

extension QuestionCategoryExt on QuestionCategory {
  String get label => switch (this) {
        QuestionCategory.vocab => '文字・語彙',
        QuestionCategory.grammar => '文法',
        QuestionCategory.reading => '讀解',
      };

  static QuestionCategory fromString(String value) {
    switch (value) {
      case 'grammar':
        return QuestionCategory.grammar;
      case 'reading':
        return QuestionCategory.reading;
      default:
        return QuestionCategory.vocab;
    }
  }
}

enum QuestionSubtype {
  kanjiReading,
  kanjiWriting,
  vocabContext,
  synonym,
  vocabUsage,
  grammarChoice,
  starReorder,
  readingShort,
  listeningComprehension,
}

extension QuestionSubtypeExt on QuestionSubtype {
  String get label => switch (this) {
        QuestionSubtype.kanjiReading => '漢字讀音',
        QuestionSubtype.kanjiWriting => '漢字寫法',
        QuestionSubtype.vocabContext => '文脈規定',
        QuestionSubtype.synonym => '言い換え類義',
        QuestionSubtype.vocabUsage => '詞彙用法',
        QuestionSubtype.grammarChoice => '文法選擇',
        QuestionSubtype.starReorder => '文句重組 ★',
        QuestionSubtype.readingShort => '短篇／新聞讀解',
        QuestionSubtype.listeningComprehension => '聽解理解',
      };

  static QuestionSubtype fromString(String value) {
    switch (value) {
      case 'kanji-reading':
        return QuestionSubtype.kanjiReading;
      case 'kanji-writing':
        return QuestionSubtype.kanjiWriting;
      case 'vocab-context':
        return QuestionSubtype.vocabContext;
      case 'synonym':
        return QuestionSubtype.synonym;
      case 'vocab-usage':
        return QuestionSubtype.vocabUsage;
      case 'grammar-choice':
        return QuestionSubtype.grammarChoice;
      case 'star-reorder':
        return QuestionSubtype.starReorder;
      case 'reading-short':
        return QuestionSubtype.readingShort;
      case 'listening-comprehension':
        return QuestionSubtype.listeningComprehension;
      default:
        return QuestionSubtype.vocabUsage;
    }
  }
}

class JlptQuestion {
  final String id;
  final JlptLevel level;
  final QuestionCategory category;
  final QuestionSubtype subtype;
  final String? passage;
  final String prompt;
  final List<String> options;
  final int answerIndex;
  final String audioText;
  final String explanation;
  final String? keyPoint;

  const JlptQuestion({
    required this.id,
    required this.level,
    required this.category,
    required this.subtype,
    this.passage,
    required this.prompt,
    required this.options,
    required this.answerIndex,
    required this.audioText,
    required this.explanation,
    this.keyPoint,
  });

  factory JlptQuestion.fromJson(Map<String, dynamic> json) {
    return JlptQuestion(
      id: json['id'] as String,
      level: JlptLevelExt.fromString(json['level'] as String? ?? 'N5'),
      category: QuestionCategoryExt.fromString(json['category'] as String? ?? 'vocab'),
      subtype: QuestionSubtypeExt.fromString(json['subtype'] as String? ?? 'vocab-usage'),
      passage: json['passage'] as String?,
      prompt: json['prompt'] as String,
      options: (json['options'] as List<dynamic>).map((e) => e.toString()).toList(),
      answerIndex: (json['answerIndex'] as num).toInt(),
      audioText: json['audioText'] as String? ?? '',
      explanation: json['explanation'] as String? ?? '',
      keyPoint: json['keyPoint'] as String?,
    );
  }
}

class AnswerRecord {
  final String questionId;
  final JlptLevel level;
  final QuestionCategory category;
  final bool isCorrect;
  final int timestamp;

  const AnswerRecord({
    required this.questionId,
    required this.level,
    required this.category,
    required this.isCorrect,
    required this.timestamp,
  });

  Map<String, dynamic> toJson() => {
        'questionId': questionId,
        'level': level.code,
        'category': category.name,
        'isCorrect': isCorrect,
        'timestamp': timestamp,
      };

  factory AnswerRecord.fromJson(Map<String, dynamic> json) => AnswerRecord(
        questionId: json['questionId'] as String,
        level: JlptLevelExt.fromString(json['level'] as String? ?? 'N5'),
        category: QuestionCategoryExt.fromString(json['category'] as String? ?? 'vocab'),
        isCorrect: json['isCorrect'] as bool? ?? false,
        timestamp: (json['timestamp'] as num?)?.toInt() ?? 0,
      );
}

class StudyStats {
  final int totalAnswered;
  final int totalCorrect;
  final int streakDays;
  final String? lastStudyDate;
  final int todayCount;
  final List<AnswerRecord> history;
  final List<String> wrongIds;
  final Map<String, int> wrongStreaks;
  final List<String> bookmarkIds;

  const StudyStats({
    this.totalAnswered = 0,
    this.totalCorrect = 0,
    this.streakDays = 0,
    this.lastStudyDate,
    this.todayCount = 0,
    this.history = const [],
    this.wrongIds = const [],
    this.wrongStreaks = const {},
    this.bookmarkIds = const [],
  });

  Map<String, dynamic> toJson() => {
        'totalAnswered': totalAnswered,
        'totalCorrect': totalCorrect,
        'streakDays': streakDays,
        'lastStudyDate': lastStudyDate,
        'todayCount': todayCount,
        'history': history.map((e) => e.toJson()).toList(),
        'wrongIds': wrongIds,
        'wrongStreaks': wrongStreaks,
        'bookmarkIds': bookmarkIds,
      };

  factory StudyStats.fromJson(Map<String, dynamic> json) {
    final streaksRaw = json['wrongStreaks'] as Map<String, dynamic>? ?? {};
    return StudyStats(
      totalAnswered: (json['totalAnswered'] as num?)?.toInt() ?? 0,
      totalCorrect: (json['totalCorrect'] as num?)?.toInt() ?? 0,
      streakDays: (json['streakDays'] as num?)?.toInt() ?? 0,
      lastStudyDate: json['lastStudyDate'] as String?,
      todayCount: (json['todayCount'] as num?)?.toInt() ?? 0,
      history: (json['history'] as List<dynamic>? ?? [])
          .map((e) => AnswerRecord.fromJson(e as Map<String, dynamic>))
          .toList(),
      wrongIds: (json['wrongIds'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
      wrongStreaks: streaksRaw.map((k, v) => MapEntry(k, (v as num).toInt())),
      bookmarkIds:
          (json['bookmarkIds'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
    );
  }
}

class AppSettings {
  final bool showFurigana;
  final bool isDark;
  final double speechRate;
  final bool autoSpeakPrompt;
  final bool autoSpeakAnswer;
  final bool showOptionAudio;

  const AppSettings({
    this.showFurigana = true,
    this.isDark = false,
    this.speechRate = 0.5, // flutter_tts 0.5 is natural normal speed on Android
    this.autoSpeakPrompt = false,
    this.autoSpeakAnswer = false,
    this.showOptionAudio = true,
  });

  AppSettings copyWith({
    bool? showFurigana,
    bool? isDark,
    double? speechRate,
    bool? autoSpeakPrompt,
    bool? autoSpeakAnswer,
    bool? showOptionAudio,
  }) {
    return AppSettings(
      showFurigana: showFurigana ?? this.showFurigana,
      isDark: isDark ?? this.isDark,
      speechRate: speechRate ?? this.speechRate,
      autoSpeakPrompt: autoSpeakPrompt ?? this.autoSpeakPrompt,
      autoSpeakAnswer: autoSpeakAnswer ?? this.autoSpeakAnswer,
      showOptionAudio: showOptionAudio ?? this.showOptionAudio,
    );
  }

  Map<String, dynamic> toJson() => {
        'showFurigana': showFurigana,
        'isDark': isDark,
        'speechRate': speechRate,
        'autoSpeakPrompt': autoSpeakPrompt,
        'autoSpeakAnswer': autoSpeakAnswer,
        'showOptionAudio': showOptionAudio,
      };

  factory AppSettings.fromJson(Map<String, dynamic> json) => AppSettings(
        showFurigana: json['showFurigana'] as bool? ?? true,
        isDark: json['isDark'] as bool? ?? false,
        speechRate: (json['speechRate'] as num?)?.toDouble() ?? 0.5,
        autoSpeakPrompt: json['autoSpeakPrompt'] as bool? ?? false,
        autoSpeakAnswer: json['autoSpeakAnswer'] as bool? ?? false,
        showOptionAudio: json['showOptionAudio'] as bool? ?? true,
      );
}
