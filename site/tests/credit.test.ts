// The TypeScript credit model must reproduce stresstest.credit: golden outputs come from
// scripts/export_site_data.py (same engine results the site loads).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { col, num, type Frame } from "../src/lib/frame";
import { creditRows, lifetime, resolveModel, type Assumptions } from "../src/lib/credit";
import { context, type Base, type Meta, type Variant } from "../src/lib/model";

const data = resolve(__dirname, "../public/data");
const read = <T>(p: string): T => JSON.parse(readFileSync(p, "utf8")) as T;
const meta = read<Meta>(`${data}/meta.json`);

interface Case {
  assumptions: Partial<Assumptions>;
  transition: string;
  model: string;
  credit: Frame;
  lifetime: Frame;
}

const close = (got: number, want: number, rel = 2e-4) => {
  if (!Number.isFinite(want)) return !Number.isFinite(got) || Math.abs(got) > 1e12;
  return Math.abs(got - want) <= rel * Math.max(1, Math.abs(want));
};

for (const slug of ["india_thermal_power_fleet", "global_large_power_plants"]) {
  const base = read<Base>(`${data}/${slug}/base.json`);
  const variant = read<Variant>(`${data}/${slug}/${base.defaultVariant}.json`);
  const cases = read<Record<string, Case>>(resolve(__dirname, `golden/${slug}.json`));

  describe(slug, () => {
    for (const [name, c] of Object.entries(cases)) {
      it(`matches Python: ${name}`, () => {
        const a = { ...meta.creditDefaults, ...c.assumptions } as Assumptions;
        const ctx = context(meta, base, variant, a);
        const model = resolveModel(ctx, a, c.transition, c.model);
        const rows = creditRows(ctx, a, c.transition, model);
        const byKey = new Map(rows.map((r) => [`${r.id}|${r.scenario}|${r.horizon}`, r]));

        const g = c.credit;
        const ids = col<string>(g, "asset_id");
        const sc = col<string>(g, "scenario");
        const hz = col<string>(g, "horizon");
        const grade = col<string | null>(g, "grade");
        const usedModel = col<string | null>(g, "ngfs_model").find((m) => m);
        if (usedModel) expect(model).toBe(usedModel);
        const checks: [string, keyof (typeof rows)[number]][] = [
          ["ead", "ead"],
          ["dscr", "dscr"],
          ["dscr_event", "dscrEvent"],
          ["pd", "pd"],
          ["lgd", "lgd"],
          ["el", "el"],
          ["ltv", "ltv"],
          ["transition_cost", "transitionCost"],
          ["carbon_cost", "carbonCost"],
          ["utilisation", "utilisation"],
          ["climate_cost", "climateCost"],
          ["event_cost", "eventCost"],
        ];
        const cols = Object.fromEntries(checks.map(([k]) => [k, num(g, k)]));
        const retired = col<boolean>(g, "retired");
        const bad: string[] = [];
        for (let i = 0; i < g.n; i++) {
          const r = byKey.get(`${ids[i]}|${sc[i]}|${hz[i]}`);
          if (!r) {
            bad.push(`missing ${ids[i]} ${sc[i]} ${hz[i]}`);
            continue;
          }
          for (const [k, field] of checks) {
            const want = cols[k][i];
            const got = r[field] as number;
            if (Number.isNaN(want) && (Number.isNaN(got) || got === 0 || !Number.isFinite(got))) continue;
            // LTV divides by collateral left after the haircut; where almost nothing is left (LTV over 10x) the
            // export's 6-digit rounding is magnified, so those compare at 0.5%.
            const rel = k === "ltv" && Math.abs(want) > 10 ? 5e-3 : 2e-4;
            if (!close(got, want, rel)) bad.push(`${ids[i]} ${sc[i]} ${hz[i]} ${k}: ${got} vs ${want}`);
          }
          if ((r.grade ?? null) !== (grade[i] ?? null)) bad.push(`${ids[i]} ${sc[i]} ${hz[i]} grade ${r.grade} vs ${grade[i]}`);
          if (r.retired !== retired[i]) bad.push(`${ids[i]} ${sc[i]} ${hz[i]} retired ${r.retired} vs ${retired[i]}`);
        }
        expect(bad.slice(0, 10)).toEqual([]);

        const { loans } = lifetime(ctx, rows, a, c.transition, model);
        const lk = new Map(loans.map((l) => [`${l.id}|${l.scenario}`, l]));
        const L = c.lifetime;
        const lid = col<string>(L, "asset_id");
        const ls = col<string>(L, "scenario");
        const el = num(L, "lifetime_el");
        const pd = num(L, "lifetime_pd");
        const worst = col<string | null>(L, "worst_grade");
        const lbad: string[] = [];
        for (let i = 0; i < L.n; i++) {
          const l = lk.get(`${lid[i]}|${ls[i]}`);
          if (!l) {
            lbad.push(`missing ${lid[i]} ${ls[i]}`);
            continue;
          }
          if (!close(l.lifetimeEl, el[i])) lbad.push(`${lid[i]} ${ls[i]} lifetime_el ${l.lifetimeEl} vs ${el[i]}`);
          if (!close(l.lifetimePd, pd[i])) lbad.push(`${lid[i]} ${ls[i]} lifetime_pd ${l.lifetimePd} vs ${pd[i]}`);
          if ((l.worstGrade ?? null) !== (worst[i] ?? null)) lbad.push(`${lid[i]} ${ls[i]} worst ${l.worstGrade} vs ${worst[i]}`);
        }
        expect(lbad.slice(0, 10)).toEqual([]);
      });
    }
  });
}

// The transition sensitivity table varies pass-through: rebuilding the loan book for each level must change the result.
describe("sensitivity inputs", () => {
  it("contract pass-through changes lifetime loss under NDCs", async () => {
    const { withAssumptions } = await import("../src/lib/model");
    const { portfolioLifetime } = await import("../src/lib/credit");
    const base = read<Base>(`${data}/india_thermal_power_fleet/base.json`);
    const variant = read<Variant>(`${data}/india_thermal_power_fleet/${base.defaultVariant}.json`);
    const a = meta.creditDefaults as Assumptions;
    const ctx = context(meta, base, variant, a);
    const bps = [0, 1].map((pt) => {
      const a2 = { ...a, carbon_pass_through: pt };
      const c2 = withAssumptions(ctx, meta, base, a2);
      const rows = creditRows(c2, a2, "ndcs", "GCAM");
      return portfolioLifetime(lifetime(c2, rows, a2, "ndcs", "GCAM").loans, new Set()).get("ssp585")!.lifetimeElBps;
    });
    expect(bps[0]).toBeGreaterThan(bps[1] * 1.5);
  });
});
