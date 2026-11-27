import { formatCents, parseAmountToCents } from '../src/money';

describe('parseAmountToCents', () => {
  it('converts a whole-pound amount', () => {
    expect(parseAmountToCents('10.00')).toBe(1000);
  });

  it('converts an amount with pence', () => {
    expect(parseAmountToCents('12.10')).toBe(1210);
  });

  it('rejects a non-numeric amount', () => {
    expect(() => parseAmountToCents('abc')).toThrow(/not a valid amount/i);
  });
});

describe('formatCents', () => {
  it('formats a positive amount', () => {
    expect(formatCents(1210)).toBe('$12.10');
  });

  it('formats a negative amount', () => {
    expect(formatCents(-500)).toBe('-$5.00');
  });
});
