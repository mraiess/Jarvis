// FIXME: empty invoices return a non-finite average.
// TODO: document rounding for fractional totals.
export const average = (values: number[]) =>
  values.reduce((sum, n) => sum + n, 0) / values.length;
