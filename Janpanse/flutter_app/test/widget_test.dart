import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_app/main.dart';

void main() {
  testWidgets('KotonohaJlptApp builds smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const KotonohaJlptApp());
    expect(find.byType(KotonohaJlptApp), findsOneWidget);
  });
}
