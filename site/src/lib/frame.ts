// Columnar tables as written by scripts/export_site_data.py.

export type Column = (number | null)[] | (string | null)[] | boolean[] | { levels: string[]; codes: number[] };
export interface Frame {
  n: number;
  columns: Record<string, Column>;
}

/** Decode one column: categorical codes become their labels; numbers keep nulls as NaN. */
export function col<T = number>(f: Frame, name: string): T[] {
  const c = f.columns[name];
  if (c === undefined) return new Array(f.n).fill(null) as T[];
  if (!Array.isArray(c)) return c.codes.map((i) => c.levels[i]) as T[];
  return c as T[];
}

export function num(f: Frame, name: string): Float64Array {
  const c = f.columns[name];
  const out = new Float64Array(f.n).fill(NaN);
  if (c === undefined || !Array.isArray(c)) return out;
  for (let i = 0; i < f.n; i++) {
    const v = c[i] as number | null;
    out[i] = v === null || v === undefined ? NaN : Number(v);
  }
  return out;
}

export function has(f: Frame, name: string): boolean {
  return f.columns[name] !== undefined;
}

/** Rows as objects (for small tables). */
export function rows<T = Record<string, unknown>>(f: Frame): T[] {
  const names = Object.keys(f.columns);
  const cols = names.map((n) => col(f, n));
  return Array.from({ length: f.n }, (_, i) => Object.fromEntries(names.map((n, j) => [n, cols[j][i]])) as T);
}
