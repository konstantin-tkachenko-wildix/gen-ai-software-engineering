/**
 * Splitting a bill between diners.
 */

export function splitEvenly(totalCents: number, people: number): number[] {
  if (!Number.isInteger(people) || people < 1) {
    throw new Error('people must be a positive integer');
  }

  const share = Math.round(totalCents / people);
  return new Array<number>(people).fill(share);
}

export function sumShares(shares: number[]): number {
  return shares.reduce((total, share) => total + share, 0);
}
