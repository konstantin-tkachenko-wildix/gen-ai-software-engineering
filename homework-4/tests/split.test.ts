import { splitEvenly, sumShares } from '../src/split';

describe('splitEvenly', () => {
  it('splits a bill that divides exactly between four people', () => {
    expect(splitEvenly(1000, 4)).toEqual([250, 250, 250, 250]);
  });

  it('splits a bill that divides exactly between three people', () => {
    expect(splitEvenly(900, 3)).toEqual([300, 300, 300]);
  });

  it('rejects a non-positive number of people', () => {
    expect(() => splitEvenly(1000, 0)).toThrow(/positive integer/);
  });

  it('splits a bill that does not divide evenly, summing to the total', () => {
    // Regression test for Change 1: fixed rounding algorithm
    // 1000 cents / 3 people should be [334, 333, 333] using floor + remainder
    // Old Math.round approach would give [333, 333, 333] = 999 (missing 1 cent)
    const shares = splitEvenly(1000, 3);
    expect(sumShares(shares)).toBe(1000);
    expect(shares).toEqual([334, 333, 333]);
  });

  it('distributes the remainder to the first people when dividing unevenly', () => {
    // Boundary test: remainder distribution algorithm
    // 1000 / 7 = 142 remainder 6
    // First 6 people get 143, last 1 gets 142
    const shares = splitEvenly(1000, 7);
    expect(shares).toEqual([143, 143, 143, 143, 143, 143, 142]);
    expect(sumShares(shares)).toBe(1000);
  });

  it('splits with remainder of 1 cent over two people', () => {
    // Boundary test: smallest remainder case
    // 101 / 2 = 50 remainder 1
    // First person gets 51, second gets 50
    const shares = splitEvenly(101, 2);
    expect(shares).toEqual([51, 50]);
    expect(sumShares(shares)).toBe(101);
  });
});

describe('sumShares', () => {
  it('adds the shares back up', () => {
    expect(sumShares([250, 250, 250, 250])).toBe(1000);
  });
});
