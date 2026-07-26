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
});

describe('sumShares', () => {
  it('adds the shares back up', () => {
    expect(sumShares([250, 250, 250, 250])).toBe(1000);
  });
});
