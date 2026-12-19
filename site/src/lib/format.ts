// Number formatting shared by every view (same rules as the Streamlit app's fmt_money).

export function money(v: number, unit = ""): string {
  const prefix = unit ? `${unit} ` : "";
  if (!Number.isFinite(v)) return "–";
  const x = Math.abs(v) >= 0.5 ? v : 0;
  for (const [div, suffix] of [
    [1e9, "bn"],
    [1e6, "M"],
    [1e3, "k"],
  ] as const) {
    if (Math.abs(x) >= div) {
      const digits = Math.abs(x) / div >= 100 ? 0 : 1;
      return `${prefix}${(x / div).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}${suffix}`;
    }
  }
  return `${prefix}${x.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

export const fixed = (v: number, d = 2) => (Number.isFinite(v) ? v.toFixed(d) : "–");
export const pct = (v: number, d = 2) => (Number.isFinite(v) ? `${v.toFixed(d)}%` : "–");
export const signed = (v: number, d = 2, unit = "") => (Number.isFinite(v) ? `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(d)}${unit}` : "–");
export const int = (v: number) => (Number.isFinite(v) ? Math.round(v).toLocaleString("en-US") : "–");
export const share = (v: number, d = 0) => (Number.isFinite(v) ? `${(v * 100).toFixed(d)}%` : "–");
export const bps = (v: number) => (Number.isFinite(v) ? `${Math.round(v).toLocaleString("en-US")} bps` : "–");
