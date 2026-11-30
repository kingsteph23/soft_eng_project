import { describe, expect, it } from 'vitest';

import { bestPortion, formatAmount, formatCount, portionText } from './portions';

const burrito = [
  { id: 1, description: 'Quantity not specified', gram_weight: '290', position: 0 },
  { id: 2, description: '1 burrito', gram_weight: '290', position: 1 },
  { id: 3, description: '1 cup', gram_weight: '145', position: 2 },
];

describe('household portions', () => {
  it('formats counts as fractions', () => {
    expect(formatCount(1)).toBe('1');
    expect(formatCount(1.5)).toBe('1½');
    expect(formatCount(0.25)).toBe('¼');
    expect(formatCount(2.75)).toBe('2¾');
    expect(formatCount(1.3)).toBe('1.3');
  });

  it('names amounts like people do', () => {
    expect(portionText({ description: '1 cup, chopped', gram_weight: '125', position: 0 }, 2)).toBe(
      '2 cups, chopped',
    );
    expect(portionText({ description: '1 sandwich', gram_weight: '200', position: 0 }, 2)).toBe(
      '2 sandwiches',
    );
    expect(portionText({ description: '1 large', gram_weight: '50', position: 0 }, 2)).toBe(
      '2 × large',
    );
    expect(portionText({ description: '1 burrito', gram_weight: '290', position: 0 }, 1)).toBe(
      '1 burrito',
    );
  });

  it('picks the most natural measure and never "quantity not specified"', () => {
    expect(bestPortion(burrito, 290)?.id).toBe(2);
    expect(formatAmount(290, burrito)).toBe('1 burrito (290 g)');
    expect(formatAmount(145, burrito)).toBe('1 cup (145 g)');
    expect(formatAmount(5000, burrito)).toBe('5000 g');
    expect(formatAmount(290, burrito, 3)).toBe('2 cups (290 g)'); // the user's chosen measure
  });
});
