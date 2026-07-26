import { addTip, applyDiscount, computeTotalCents } from '../src/discount';

describe('applyDiscount', () => {
  it('takes ten percent off', () => {
    expect(applyDiscount(2000, 10)).toBe(1800);
  });

  it('leaves the amount alone when there is no discount', () => {
    expect(applyDiscount(2000, 0)).toBe(2000);
  });
});

describe('addTip', () => {
  it('adds a twenty percent tip', () => {
    expect(addTip(2000, 20)).toBe(2400);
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
