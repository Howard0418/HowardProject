import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/jlpt_models.dart';

class StorageService {
  static const _statsKey = 'kotonoha_jlpt_stats_v1';
  static const _settingsKey = 'kotonoha_jlpt_settings_v1';
  static const int srsMasterThreshold = 2;

  String _todayStr([DateTime? dt]) {
    final now = dt ?? DateTime.now();
    final y = now.year.toString();
    final m = now.month.toString().padLeft(2, '0');
    final d = now.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  Future<StudyStats> loadStats() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_statsKey);
    if (raw == null) return const StudyStats();
    try {
      final parsed = StudyStats.fromJson(jsonDecode(raw) as Map<String, dynamic>);
      final today = _todayStr();
      return StudyStats(
        totalAnswered: parsed.totalAnswered,
        totalCorrect: parsed.totalCorrect,
        streakDays: parsed.streakDays,
        lastStudyDate: parsed.lastStudyDate,
        todayCount: parsed.lastStudyDate == today ? parsed.todayCount : 0,
        history: parsed.history,
        wrongIds: parsed.wrongIds,
        wrongStreaks: parsed.wrongStreaks,
        bookmarkIds: parsed.bookmarkIds,
      );
    } catch (_) {
      return const StudyStats();
    }
  }

  Future<void> saveStats(StudyStats stats) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_statsKey, jsonEncode(stats.toJson()));
  }

  StudyStats recordAnswer(StudyStats prev, JlptQuestion q, bool isCorrect) {
    final today = _todayStr();
    final yesterday = _todayStr(DateTime.now().subtract(const Duration(days: 1)));

    int nextStreak;
    if (prev.lastStudyDate == today) {
      nextStreak = prev.streakDays < 1 ? 1 : prev.streakDays;
    } else if (prev.lastStudyDate == yesterday) {
      nextStreak = prev.streakDays + 1;
    } else {
      nextStreak = 1;
    }

    final nextWrongIds = List<String>.from(prev.wrongIds);
    final nextWrongStreaks = Map<String, int>.from(prev.wrongStreaks);

    if (!isCorrect) {
      if (!nextWrongIds.contains(q.id)) {
        nextWrongIds.insert(0, q.id);
      }
      nextWrongStreaks[q.id] = 0;
    } else if (nextWrongIds.contains(q.id)) {
      final updated = (nextWrongStreaks[q.id] ?? 0) + 1;
      if (updated >= srsMasterThreshold) {
        nextWrongIds.remove(q.id);
        nextWrongStreaks.remove(q.id);
      } else {
        nextWrongStreaks[q.id] = updated;
      }
    }

    final trimmedHistory = prev.history.length > 499
        ? prev.history.sublist(prev.history.length - 499)
        : List<AnswerRecord>.from(prev.history);

    trimmedHistory.add(
      AnswerRecord(
        questionId: q.id,
        level: q.level,
        category: q.category,
        isCorrect: isCorrect,
        timestamp: DateTime.now().millisecondsSinceEpoch,
      ),
    );

    return StudyStats(
      totalAnswered: prev.totalAnswered + 1,
      totalCorrect: prev.totalCorrect + (isCorrect ? 1 : 0),
      streakDays: nextStreak,
      lastStudyDate: today,
      todayCount: prev.lastStudyDate == today ? prev.todayCount + 1 : 1,
      history: trimmedHistory,
      wrongIds: nextWrongIds,
      wrongStreaks: nextWrongStreaks,
      bookmarkIds: prev.bookmarkIds,
    );
  }

  Future<AppSettings> loadSettings() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_settingsKey);
    if (raw == null) return const AppSettings();
    try {
      return AppSettings.fromJson(jsonDecode(raw) as Map<String, dynamic>);
    } catch (_) {
      return const AppSettings();
    }
  }

  Future<void> saveSettings(AppSettings settings) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_settingsKey, jsonEncode(settings.toJson()));
  }

  Future<void> clearAll() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_statsKey);
  }
}
