import 'package:flutter/material.dart';

class WashiColors {
  static const washi = Color(0xFFFAF8F5);
  static const washiCard = Color(0xFFFFFFFF);
  static const washiMuted = Color(0xFFF2EFE9);
  static const sumi = Color(0xFF2B2B2B);
  static const sumiLight = Color(0xFF6B6863);
  static const ai = Color(0xFF2B4C65);
  static const aiSoft = Color(0xFFEDF2F6);
  static const matcha = Color(0xFF4A7C59);
  static const matchaSoft = Color(0xFFEEF5F0);
  static const shu = Color(0xFFC84B31);
  static const shuSoft = Color(0xFFFBEFEC);
  static const line = Color(0xFFE6E1D8);

  // Dark (墨夜和風)
  static const darkBg = Color(0xFF181817);
  static const darkCard = Color(0xFF222220);
  static const darkMuted = Color(0xFF2C2B28);
  static const darkText = Color(0xFFEAE6DF);
  static const darkTextLight = Color(0xFFA5A097);
  static const darkLine = Color(0xFF36342F);
}

ThemeData buildWashiTheme({required bool isDark}) {
  final bg = isDark ? WashiColors.darkBg : WashiColors.washi;
  final card = isDark ? WashiColors.darkCard : WashiColors.washiCard;
  final text = isDark ? WashiColors.darkText : WashiColors.sumi;
  final line = isDark ? WashiColors.darkLine : WashiColors.line;

  return ThemeData(
    useMaterial3: true,
    brightness: isDark ? Brightness.dark : Brightness.light,
    scaffoldBackgroundColor: bg,
    colorScheme: ColorScheme.fromSeed(
      seedColor: WashiColors.ai,
      brightness: isDark ? Brightness.dark : Brightness.light,
      primary: WashiColors.ai,
      surface: card,
    ),
    cardTheme: CardThemeData(
      color: card,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: line),
      ),
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: bg,
      foregroundColor: text,
      elevation: 0,
      scrolledUnderElevation: 0,
    ),
  );
}
