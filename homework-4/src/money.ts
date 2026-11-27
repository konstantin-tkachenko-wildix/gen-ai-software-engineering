/**
 * Money is represented as integer cents everywhere inside the application.
 * Only the parse and format boundaries deal with decimal strings.
 */

export function parseAmountToCents(amount: string): number {
  const value = Number(amount);
  if (!Number.isFinite(value)) {
    throw new Error(`Not a valid amount: ${amount}`);
  }
  return Math.round(value * 100);
}

export function formatCents(cents: number): string {
  const sign = cents < 0 ? '-' : '';
  const absolute = Math.abs(cents);
  return `${sign}$${(absolute / 100).toFixed(2)}`;
}
