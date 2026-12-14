import 'package:flutter/material.dart';
import '../theme/washi_theme.dart';

class RubyText extends StatelessWidget {
  final String text;
  final bool showFurigana;
  final double fontSize;
  final FontWeight fontWeight;
  final Color? color;

  const RubyText({
    super.key,
    required this.text,
    required this.showFurigana,
    this.fontSize = 16,
    this.fontWeight = FontWeight.w400,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final baseColor = color ?? (isDark ? WashiColors.darkText : WashiColors.sumi);
    final subColor = isDark ? WashiColors.darkTextLight : WashiColors.sumiLight;
    final regex = RegExp(r'(\{[^|{}]+\|[^|{}]+\}|\[\[[^\[\]]+\]\]|★)');

    final spans = <InlineSpan>[];
    var lastEnd = 0;

    for (final match in regex.allMatches(text)) {
      if (match.start > lastEnd) {
        spans.add(
          TextSpan(
            text: text.substring(lastEnd, match.start),
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: fontWeight,
              color: baseColor,
              height: 1.85,
            ),
          ),
        );
      }

      final token = match.group(0)!;
      if (token.startsWith('{') && token.endsWith('}')) {
        final inner = token.substring(1, token.length - 1);
        final sep = inner.indexOf('|');
        if (sep != -1) {
          final kanji = inner.substring(0, sep);
          final reading = inner.substring(sep + 1);
          if (showFurigana) {
            spans.add(
              WidgetSpan(
                alignment: PlaceholderAlignment.baseline,
                baseline: TextBaseline.alphabetic,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      reading,
                      style: TextStyle(
                        fontSize: fontSize * 0.56,
                        color: subColor,
                        height: 1.0,
                      ),
                    ),
                    Text(
                      kanji,
                      style: TextStyle(
                        fontSize: fontSize,
                        fontWeight: fontWeight,
                        color: baseColor,
                        height: 1.2,
                      ),
                    ),
                  ],
                ),
              ),
            );
          } else {
            spans.add(
              TextSpan(
                text: kanji,
                style: TextStyle(
                  fontSize: fontSize,
                  fontWeight: fontWeight,
                  color: baseColor,
                  height: 1.85,
                ),
              ),
            );
          }
        }
      } else if (token.startsWith('[[') && token.endsWith(']]')) {
        final target = token.substring(2, token.length - 2);
        spans.add(
          TextSpan(
            text: ' $target ',
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: FontWeight.w700,
              color: isDark ? const Color(0xFF7CA7C9) : WashiColors.ai,
              decoration: TextDecoration.underline,
              decorationThickness: 2,
              height: 1.85,
            ),
          ),
        );
      } else if (token == '★') {
        spans.add(
          WidgetSpan(
            alignment: PlaceholderAlignment.middle,
            child: Container(
              margin: const EdgeInsets.symmetric(horizontal: 4),
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: isDark ? const Color(0xFF233340) : WashiColors.aiSoft,
                borderRadius: BorderRadius.circular(6),
                border: Border.all(color: WashiColors.ai.withValues(alpha: 0.4)),
              ),
              child: const Text(
                '★',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.bold,
                  color: WashiColors.ai,
                ),
              ),
            ),
          ),
        );
      }
      lastEnd = match.end;
    }

    if (lastEnd < text.length) {
      spans.add(
        TextSpan(
          text: text.substring(lastEnd),
          style: TextStyle(
            fontSize: fontSize,
            fontWeight: fontWeight,
            color: baseColor,
            height: 1.85,
          ),
        ),
      );
    }

    return Text.rich(TextSpan(children: spans));
  }
}
