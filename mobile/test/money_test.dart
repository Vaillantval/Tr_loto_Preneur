import 'package:flutter_test/flutter_test.dart';
import 'package:lotopreneur/core/money.dart';

void main() {
  group('Money', () {
    test('lit les montants de l’API en centimes entiers', () {
      expect(Money.parse('250.00').cents, 25000);
      expect(Money.parse('-75.5').cents, -7550);
      expect(Money.parse('100').cents, 10000);
      expect(Money.parse('0.07').cents, 7);
      expect(Money.parse(null), Money.zero);
      expect(() => Money.parse('12a'), throwsFormatException);
    });

    test('pas d’erreur d’arrondi flottant', () {
      final total = Money.parse('0.10') + Money.parse('0.20');
      expect(total, Money.parse('0.30'));
      expect((Money.parse('25.00') * 3).toApi(), '75.00');
    });

    test('saisie utilisateur avec virgule ou point', () {
      expect(Money.tryParseInput('512,5'), Money.parse('512.50'));
      expect(Money.tryParseInput(' 1 000 '), Money.parse('1000'));
      expect(Money.tryParseInput('12.345'), isNull);
      expect(Money.tryParseInput('abc'), isNull);
      expect(Money.tryParseInput(''), isNull);
    });

    test('format envoyé à l’API', () {
      expect(Money.parse('512.5').toApi(), '512.50');
      expect(Money.parse('-2.5').toApi(), '-2.50');
    });

    test('affichage localisé, kreyòl au format français', () {
      final value = Money.parse('1250.50');
      expect(value.format('en'), '1,250.50 HTG');
      expect(value.format('fr'), contains('250,50 HTG'));
      expect(value.format('ht'), value.format('fr'));
      expect(Money.parse('100').format('en'), '100 HTG');
      expect(Money.parse('-2.5').format('en'), '-2.50 HTG');
    });

    test('comparaisons', () {
      expect(Money.parse('10') < Money.parse('10.01'), isTrue);
      expect(Money.parse('10') >= Money.parse('10'), isTrue);
      expect(Money.parse('-1').isNegative, isTrue);
    });
  });
}
