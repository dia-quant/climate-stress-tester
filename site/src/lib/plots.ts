// Chart builders (Observable Plot), styled for the dark theme. Each takes the container width.
import * as Plot from "@observablehq/plot";

export const INK = "#eceef2";
export const INK_2 = "#9198a5";
export const RULE = "#272c35";
export const SCENARIO_COLOURS: Record<string, string> = { ssp245: "#7fd1ce", ssp585: "#f4a261" };
export const HAZARD_COLOURS: Record<string, string> = {
  coastal_flood: "#8db4f0",
  riverine_flood: "#c6e47a",
  cyclone_wind: "#c1a3f0",
};
export const BASELINE = "#9198a5";

const style = { background: "transparent", color: INK_2, fontFamily: "Manrope Variable, system-ui, sans-serif", fontSize: "12px", overflow: "visible" };

export interface TrajectoryPoint {
  scenario: string;
  x: string; // "Today", "2030", ...
  central: number;
  low: number;
  high: number;
}

/** A metric over time, one line per scenario with its shaded range and the value at the line end. */
export function trajectory(
  points: TrajectoryPoint[],
  width: number,
  opts: { height?: number; unit?: string; yLabel?: string; names: Record<string, string> },
): Element {
  const unit = opts.unit ?? "%";
  const xs = ["Today", ...[...new Set(points.map((p) => p.x))].filter((x) => x !== "Today").sort()];
  const scen = [...new Set(points.map((p) => p.scenario))];
  const ends = scen.map((s) => points.filter((p) => p.scenario === s).sort((a, b) => xs.indexOf(a.x) - xs.indexOf(b.x)).at(-1)!);
  const fmt = (v: number) => `${v.toFixed(Math.abs(v) >= 10 ? 1 : 2)}${unit}`;
  return Plot.plot({
    width,
    height: opts.height ?? 300,
    marginLeft: 46,
    marginRight: 64,
    marginTop: 12,
    style,
    x: { domain: xs, type: "point", label: null, padding: 0.15, tickSize: 0 },
    y: { grid: true, label: null, zero: true, nice: true, tickSize: 0, tickFormat: (d: number) => `${d}${unit}` },
    color: { domain: scen, range: scen.map((s) => SCENARIO_COLOURS[s] ?? INK), legend: false },
    marks: [
      Plot.gridY({ stroke: RULE, strokeOpacity: 1 }),
      ...scen.map((s) =>
        Plot.areaY(
          points.filter((p) => p.scenario === s),
          { x: "x", y1: "low", y2: "high", fill: SCENARIO_COLOURS[s], fillOpacity: 0.13, curve: "linear" },
        ),
      ),
      Plot.line(points, { x: "x", y: "central", stroke: "scenario", strokeWidth: 2 }),
      Plot.dot(points, { x: "x", y: "central", fill: "scenario", r: 4.5, stroke: "#16191f", strokeWidth: 2 }),
      Plot.text(ends, { x: "x", y: "central", text: (d: TrajectoryPoint) => fmt(d.central), dx: 10, textAnchor: "start", fill: INK, fontSize: 12 }),
      Plot.tip(points, Plot.pointer({ x: "x", y: "central", title: (d: TrajectoryPoint) => `${opts.names[d.scenario] ?? d.scenario}, ${d.x}\nCentral ${fmt(d.central)}\nRange ${fmt(d.low)} to ${fmt(d.high)}` })),
    ],
  });
}

/** Uncertainty by source: each bar varies one assumption; the tick is the central estimate. */
export function sourceRanges(rows: { label: string; low: number; central: number; high: number }[], width: number): Element {
  return Plot.plot({
    width,
    height: 46 * rows.length + 36,
    marginLeft: 118,
    marginRight: 16,
    style,
    x: { grid: true, label: null, zero: true, nice: true, tickSize: 0, tickFormat: (d: number) => `${d}%`, ticks: Math.max(3, Math.floor(width / 110)) },
    y: { domain: rows.map((r) => r.label), label: null, tickSize: 0, padding: 0.45 },
    marks: [
      Plot.gridX({ stroke: RULE, strokeOpacity: 1 }),
      Plot.barX(rows, { y: "label", x1: "low", x2: "high", fill: "#4a5262", rx: 5 }),
      Plot.tickX(rows, { y: "label", x: "central", stroke: INK, strokeWidth: 3 }),
      Plot.tip(rows, Plot.pointerY({ y: "label", x: "central", title: (d: { label: string; low: number; central: number; high: number }) => `${d.label}\n${d.low.toFixed(2)}% to ${d.high.toFixed(2)}%\nCentral ${d.central.toFixed(2)}%` })),
    ],
  });
}

/** Expected credit loss in each year, one line per scenario; the today's-climate reference dashed. */
export function annualLoss(
  paths: { scenario: string; year: number; el: number }[],
  width: number,
  opts: { names: Record<string, string>; reference: string; unit: string; height?: number },
): Element {
  const max = Math.max(...paths.map((p) => p.el), 0);
  const [div, suffix] = max >= 1e9 ? [1e9, "bn"] : [1e6, "M"];
  const data = paths.map((p) => ({ ...p, v: p.el / div }));
  const ref = data.filter((p) => p.scenario === opts.reference);
  const rest = data.filter((p) => p.scenario !== opts.reference);
  return Plot.plot({
    width,
    height: opts.height ?? 300,
    marginLeft: 52,
    marginRight: 16,
    marginTop: 12,
    style,
    x: { label: null, tickFormat: "d", ticks: Math.max(3, Math.floor(width / 90)), tickSize: 0 },
    y: { grid: true, label: null, zero: true, nice: true, tickSize: 0, tickFormat: (d: number) => `${d}${suffix}` },
    marks: [
      Plot.gridY({ stroke: RULE, strokeOpacity: 1 }),
      Plot.line(ref, { x: "year", y: "v", stroke: BASELINE, strokeWidth: 1.5, strokeDasharray: "5,4" }),
      Plot.line(rest, { x: "year", y: "v", z: "scenario", stroke: (d: { scenario: string }) => SCENARIO_COLOURS[d.scenario] ?? INK, strokeWidth: 2 }),
      Plot.tip(data, Plot.pointerX({ x: "year", y: "v", title: (d: { scenario: string; year: number; v: number }) => `${opts.names[d.scenario] ?? d.scenario}, ${d.year}\n${opts.unit} ${d.v.toFixed(2)}${suffix}` })),
    ],
  });
}

/** Top holdings by loss as horizontal bars; flagged holdings in red. */
export function concentration(
  rows: { name: string; value: number; flagged: boolean }[],
  width: number,
  opts: { unit: string },
): Element {
  const CRITICAL = "#ff7a6b";
  const BAR = "#c9cfdb";
  return Plot.plot({
    width,
    height: Math.max(260, 26 * rows.length + 40),
    marginLeft: Math.min(170, Math.max(90, 7 * Math.max(...rows.map((r) => r.name.length)))),
    marginRight: 20,
    style,
    x: { grid: true, label: null, nice: true, tickSize: 0, ticks: Math.max(3, Math.floor(width / 120)) },
    y: { domain: rows.map((r) => r.name), label: null, tickSize: 0, padding: 0.35 },
    marks: [
      Plot.gridX({ stroke: RULE, strokeOpacity: 1 }),
      Plot.barX(rows, { y: "name", x: "value", fill: (d: { flagged: boolean }) => (d.flagged ? CRITICAL : BAR), rx: 4 }),
      Plot.axisY({ tickSize: 0, fill: (d: string) => (rows.find((r) => r.name === d)?.flagged ? CRITICAL : INK_2) }),
      Plot.tip(rows, Plot.pointerY({ y: "name", x: "value", title: (d: { name: string; value: number }) => `${d.name}\n${opts.unit} ${d.value.toFixed(1)}M a year` })),
    ],
  });
}

/** Flood depth by return period at one asset: today, and the scenario's model median with its range. */
export function depthCurves(
  rp: number[],
  today: number[] | null,
  future: { lo: number[]; mid: number[]; hi: number[] } | null,
  width: number,
  opts: { scenarioColour: string; designDepth: number | null; floor: number; futureLabel: string },
): Element {
  const pts = (ys: number[]) => rp.map((x, i) => ({ x, y: Math.max(ys[i] ?? 0, 0) }));
  const band = future ? rp.map((x, i) => ({ x, lo: Math.max(future.lo[i] ?? 0, 0), hi: Math.max(future.hi[i] ?? 0, 0) })) : [];
  const marks: Plot.Markish[] = [Plot.gridY({ stroke: RULE, strokeOpacity: 1 })];
  if (future) {
    marks.push(Plot.areaY(band, { x: "x", y1: "lo", y2: "hi", fill: opts.scenarioColour, fillOpacity: 0.15 }));
    marks.push(Plot.line(pts(future.mid), { x: "x", y: "y", stroke: opts.scenarioColour, strokeWidth: 2 }));
    marks.push(Plot.dot(pts(future.mid), { x: "x", y: "y", fill: opts.scenarioColour, r: 3.5 }));
  }
  if (today) {
    marks.push(Plot.line(pts(today), { x: "x", y: "y", stroke: BASELINE, strokeWidth: 2 }));
    marks.push(Plot.dot(pts(today), { x: "x", y: "y", fill: BASELINE, r: 3.5 }));
  }
  if (opts.designDepth) {
    marks.push(Plot.ruleY([opts.designDepth], { stroke: INK_2, strokeDasharray: "4,3" }));
    marks.push(Plot.text([opts.designDepth], { y: (d: number) => d, frameAnchor: "right", dy: 9, text: () => `Design depth ${opts.designDepth!.toFixed(2)} m`, fill: INK_2, textAnchor: "end", fontSize: 11 }));
  }
  if (opts.floor > 0) marks.push(Plot.ruleY([opts.floor], { stroke: "#5a6170" }));
  marks.push(
    Plot.tip(
      [...(future ? pts(future.mid).map((p) => ({ ...p, s: opts.futureLabel })) : []), ...(today ? pts(today).map((p) => ({ ...p, s: "Today" })) : [])],
      Plot.pointer({ x: "x", y: "y", title: (d: { x: number; y: number; s: string }) => `${d.s}\n1-in-${d.x} year: ${d.y.toFixed(2)} m` }),
    ),
  );
  return Plot.plot({
    width,
    height: 280,
    marginLeft: 44,
    marginRight: 22,
    marginBottom: 36,
    style,
    x: { type: "log", ticks: rp, tickFormat: (d: number) => `${d}`, label: "Return period (years, log scale)", labelAnchor: "center", labelOffset: 32, tickSize: 0 },
    y: { grid: false, label: null, zero: true, nice: true, tickSize: 0, tickFormat: (d: number) => `${d} m` },
    marks,
  });
}
