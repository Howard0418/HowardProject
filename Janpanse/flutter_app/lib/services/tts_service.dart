import 'package:flutter_tts/flutter_tts.dart';

class TtsService {
  final FlutterTts _tts = FlutterTts();
  bool _initialized = false;
  bool _jaAvailable = true;

  Future<void> init() async {
    if (_initialized) return;
    try {
      final result = await _tts.isLanguageAvailable('ja-JP');
      _jaAvailable = result == true || result == 1;
      await _tts.setLanguage('ja-JP');
      await _tts.setPitch(1.0);
    } catch (_) {
      _jaAvailable = false;
    }
    _initialized = true;
  }

  static String stripMarkup(String raw) {
    return raw
        .replaceAllMapped(RegExp(r'\{([^|{}]+)\|[^|{}]+\}'), (m) => m.group(1)!)
        .replaceAll('[[', '')
        .replaceAll(']]', '');
  }

  static bool containsJapanese(String text) {
    return RegExp(r'[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9faf]').hasMatch(text);
  }

  Future<String?> speak(String rawText, {double rate = 0.5}) async {
    await init();
    if (!_jaAvailable) {
      return '裝置尚未安裝日語語音引擎，請到 Android「設定 → 系統 → 語言與輸入法 → 文字轉語音」確認 Google 語音服務已啟用日文。';
    }
    try {
      await _tts.stop();
      await _tts.setSpeechRate(rate);
      await _tts.speak(stripMarkup(rawText));
      return null;
    } catch (e) {
      return '語音播放失敗：$e';
    }
  }

  Future<void> stop() async {
    try {
      await _tts.stop();
    } catch (_) {}
  }
}
