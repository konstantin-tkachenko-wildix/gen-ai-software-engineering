/**
 * Splitting a bill between diners.
 */

export function splitEvenly(totalCents: number, people: number): number[] {
  if (!Number.isInteger(people) || people < 1) {
    throw new Error('people must be a positive integer');
  }

  const base = Math.floor(totalCents / people);
  const remainder = totalCents - base * people;
  return Array.from({ length: people }, (_, i) => base + (i < remainder ? 1 : 0));
}

export function sumShares(shares: number[]): number {
  return shares.reduce((total, share) => total + share, 0);
}
