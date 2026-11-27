/**
 * Discount and tip arithmetic. Percentages arrive from the command line.
 */

export function applyDiscount(amountCents: number, percentOff: number): number {
  if (percentOff < 0 || percentOff > 100) {
    throw new RangeError(`discount must be between 0 and 100, got ${percentOff}`);
  }
  return amountCents - Math.round(amountCents * (percentOff / 100));
}

export function addTip(amountCents: number, tipPercent: number): number {
  if (tipPercent < 0) {
    throw new RangeError(`tip must be 0 or positive, got ${tipPercent}`);
  }
  return amountCents + Math.round(amountCents * (tipPercent / 100));
}

export function computeTotalCents(
  subtotalCents: number,
  tipPercent: number,
  discountPercent: number
): number {
  const discounted = applyDiscount(subtotalCents, discountPercent);
  return addTip(discounted, tipPercent);
}
