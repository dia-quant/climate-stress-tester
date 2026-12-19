// numpy equivalents used by the model port.

/** np.interp: linear interpolation, clamped to the end values outside xs. xs must be increasing. */
export function interp(x: number, xs: ArrayLike<number>, ys: ArrayLike<number>): number {
  const n = xs.length;
  if (n === 0) return NaN;
  if (x <= xs[0]) return ys[0];
  if (x >= xs[n - 1]) return ys[n - 1];
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] <= x) lo = mid;
    else hi = mid;
  }
  const t = (x - xs[lo]) / (xs[hi] - xs[lo]);
  return ys[lo] + t * (ys[hi] - ys[lo]);
}

export const clip = (x: number, lo: number, hi: number) => (x < lo ? lo : x > hi ? hi : x);

export function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/** Present value of 1 a year for ``years`` years at ``rate``. */
export function annuityFactor(rate: number, years: number): number {
  return rate > 0 ? (1 - (1 + rate) ** -years) / rate : years;
}

/** Outstanding balance of a level-payment loan after ``t`` years; zero from maturity on. */
export function remainingBalance(loan: number, rate: number, tenor: number, t: number): number {
  const payment = loan / annuityFactor(rate, tenor);
  const left = Math.max(tenor - Math.max(t, 0), 0);
  return left > 0 ? payment * annuityFactor(rate, left) : 0;
}
