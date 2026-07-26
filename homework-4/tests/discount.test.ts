import { addTip, applyDiscount, computeTotalCents } from '../src/discount';

describe('applyDiscount', () => {
  it('takes ten percent off', () => {
    expect(applyDiscount(2000, 10)).toBe(1800);
  });

  it('leaves the amount alone when there is no discount', () => {
    expect(applyDiscount(2000, 0)).toBe(2000);
  });

  it('rejects a discount above 100%', () => {
    // Regression test for Change 2: out-of-range discount validation
    // Old code would allow 150% discount, resulting in negative amounts
    expect(() => applyDiscount(1000, 150)).toThrow(
      RangeError
    );
    expect(() => applyDiscount(1000, 150)).toThrow(
      /discount must be between 0 and 100, got 150/
    );
  });

  it('rejects a negative discount', () => {
    // Regression test for Change 2: negative discount validation
    // Old code would allow negative discount, increasing the total
    expect(() => applyDiscount(1000, -10)).toThrow(
      RangeError
    );
    expect(() => applyDiscount(1000, -10)).toThrow(
      /discount must be between 0 and 100, got -10/
    );
  });

  it('applies 100% discount correctly', () => {
    // Boundary test: maximum valid discount
    expect(applyDiscount(2000, 100)).toBe(0);
  });
});

describe('addTip', () => {
  it('adds a twenty percent tip', () => {
    expect(addTip(2000, 20)).toBe(2400);
  });

  it('rejects a negative tip', () => {
    // Regression test for Change 3: negative tip validation
    // Old code would allow negative tip, silently reducing the total
    expect(() => addTip(1000, -5)).toThrow(
      RangeError
    );
    expect(() => addTip(1000, -5)).toThrow(
      /tip must be 0 or positive, got -5/
    );
  });

  it('accepts zero tip', () => {
    // Boundary test: minimum valid tip
    expect(addTip(2000, 0)).toBe(2000);
  });

  it('handles large tip percentages', () => {
    // Boundary test: very large tip (no upper bound)
    // 200% tip should be allowed even if unusual
    expect(addTip(1000, 200)).toBe(3000);
  });
});

describe('computeTotalCents', () => {
  it('returns the subtotal when there is no tip and no discount', () => {
    expect(computeTotalCents(2000, 0, 0)).toBe(2000);
  });

  it('discounts before tipping', () => {
    expect(computeTotalCents(2000, 20, 10)).toBe(2160);
  });
});
