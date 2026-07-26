/**
 * Discount and tip arithmetic. Percentages arrive from the command line.
 */

export function applyDiscount(amountCents: number, percentOff: number): number {
  return amountCents - Math.round(amountCents * (percentOff / 100));
}

export function addTip(amountCents: number, tipPercent: number): number {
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
