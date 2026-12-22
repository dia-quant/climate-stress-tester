<script lang="ts">
  import Chart from "../components/Chart.svelte";
  import HeatTable from "../components/HeatTable.svelte";
  import Ledger, { type Cell } from "../components/Ledger.svelte";
  import Legend from "../components/Legend.svelte";
  import Migration from "../components/Migration.svelte";
  import Panel from "../components/Panel.svelte";
  import Rich from "../components/Rich.svelte";
  import Tiles from "../components/Tiles.svelte";
  import {
    CONSTANT_BOOK_END,
    creditRows,
    centralModel,
    lifetime,
    lifetimeMigration,
    migration,
    portfolioLifetime,
    TODAY_CLIMATE,
  } from "../lib/credit";
  import { money, share } from "../lib/format";
  import { withAssumptions } from "../lib/model";
  import { annualLoss, BASELINE, SCENARIO_COLOURS } from "../lib/plots";
  import { SCENARIO_NAMES } from "../lib/results";
  import { app } from "../lib/state.svelte";
  import { MEDIAN, NONE } from "../lib/transition";

  const u = app.ui;
  const meta = $derived(app.meta!);
  const r = $derived(app.results!);
  const c = $derived(app.credit!);
  const ctx = $derived(app.ctx!);
  const unit = $derived(app.base!.currency);
  const constant = $derived(u.loanBook === "constant");
  const volume = $derived(u.outputResponse !== "fixed");
  const transName = $derived(meta.transitions[u.transition]);
  const transWord = $derived(transName.replace("NGFS ", ""));
  const scenWord = $derived(`${SCENARIO_NAMES[u.scenario]} ${u.horizon}`);
  const excluded = $derived(app.excluded);

  const now = $derived(c.portfolio.find((p) => p.scenario === "baseline")!);
  const fut = $derived(c.portfolio.find((p) => p.scenario === u.scenario && p.horizon === u.horizon)!);
  const lifeS = $derived(c.lifetime.get(u.scenario)!);
  const lifeRef = $derived(c.lifetime.get(TODAY_CLIMATE)!);
  const anyLive = $derived(fut.loans > 0);
  const repaidBy = $derived.by(() => {
    const live = c.loans.filter((l) => l.scenario === TODAY_CLIMATE && !excluded.has(l.id));
    return live.length ? Math.ceil(Math.max(...live.map((l) => l.maturity))) : null;
  });
  const excludedEad = $derived(
    c.rows.filter((x) => x.scenario === "baseline" && excluded.has(x.id)).reduce((s, x) => s + x.ead, 0),
  );

  const tiles = $derived([
    {
      key: "[[ead|Exposure]] Today",
      value: money(now.ead, unit),
      note:
        `${now.loans} loans, ` +
        (constant ? `held constant to ${CONSTANT_BOOK_END}` : `repaid by ${repaidBy}`) +
        (excluded.size ? `; ${money(excludedEad, unit)} flagged, excluded` : ""),
    },
    {
      key: constant ? `[[lifetime_el|Expected Loss]] to ${CONSTANT_BOOK_END}` : "[[lifetime_el|Lifetime Expected Loss]]",
      value: `${Math.round(lifeS.lifetimeElBps).toLocaleString("en-US")} bps`,
      note:
        `${(lifeS.lifetimeElBps / 100).toFixed(1)}% of the money lent (${money(lifeS.lifetimeEl, unit)}); ${Math.round(lifeRef.lifetimeElBps).toLocaleString("en-US")} [[bps|bps]] at today's climate; ` +
        (constant ? "discounted, book held constant" : `default probability ${share(lifeS.lifetimePd)} over the loans' life`),
      alert: lifeS.lifetimeElBps > 1.5 * lifeRef.lifetimeElBps,
    },
    {
      key: `Outstanding in ${u.horizon}`,
      value: share(fut.outstandingShare),
      note: anyLive
        ? `${constant ? "Book held constant" : "Of today's loans"}; expected loss that year ${Math.round(fut.elBps).toLocaleString("en-US")} bps`
        : "All loans repaid by then",
    },
    {
      key: "[[physical|Physical]] Climate Cost",
      value: money(fut.physicalCost, unit),
      note:
        `A year in ${u.horizon}; today ${money(now.physicalCost, unit)}` +
        (now.physicalCost > 0 && fut.physicalCost > 0 ? ` (${(fut.physicalCost / now.physicalCost).toFixed(1)}×)` : ""),
    },
    {
      key: "[[transition|Transition]] Cost",
      value: money(fut.transitionCost, unit),
      note:
        `A year in ${u.horizon}` +
        (fut.physicalCost > 0 && fut.transitionCost > 0
          ? `, ${(fut.transitionCost / fut.physicalCost).toFixed(1)}× the physical cost`
          : "") +
        `; carbon ${money(fut.carbonCost, unit)}` +
        (volume
          ? `; lost output ${money(fut.outputLoss, unit)}; fossil plants at ${share(fut.fossilUtilisation)} of today's output` +
            (fut.retired ? `, ${fut.retired} retired` : "")
          : `, after ${share(fut.passThrough)} effective [[pass_through|pass-through]]`),
      alert: fut.transitionCost > fut.physicalCost,
    },
    {
      key: "[[return_period|1-in-100 Year]] Breaches",
      value: anyLive ? `${fut.eventBreaches}` : "–",
      note:
        (anyLive
          ? `Loans that could not pay in full ([[dscr|DSCR]] below 1×) in a 1-in-100 year flood year, of ${fut.loans} outstanding in ${u.horizon}; today ${now.eventBreaches}`
          : `No loans outstanding in ${u.horizon}; today ${now.eventBreaches}`) +
        (u.insured === 0 ? "; no insurance assumed" : `; ${u.insured}% insured`),
      alert: anyLive && fut.eventBreaches > now.eventBreaches,
    },
  ]);

  const ratingNote =
    "[[rating|Climate-adjusted ratings]] are [[dscr|DSCR]]-implied: each comes from the year's average DSCR after climate and transition costs, on the master scale below, not from a full agency rating.";
  const migTable = $derived(
    anyLive
      ? migration(c.rows, ctx.scale, u.scenario, u.horizon, excluded)
      : lifetimeMigration(c.rows, c.loans, ctx.scale, u.scenario, excluded),
  );

  const paths = $derived.by(() => {
    const sums = new Map<string, number>();
    for (const y of c.years) {
      if (excluded.has(y.id)) continue;
      const k = `${y.scenario}|${y.year}`;
      sums.set(k, (sums.get(k) ?? 0) + y.el);
    }
    return [...sums].map(([k, el]) => {
      const [scenario, year] = k.split("|");
      return { scenario, year: +year, el };
    });
  });

  // Transition sensitivity: lifetime loss for every NGFS scenario and contract pass-through, one model per row
  // (chosen at the current assumptions and held across the row, so more pass-through never raises the loss).
  const PASS = [0, 50, 75, 100];
  const sensitivity = $derived.by(() => {
    const a = app.assumptions!;
    return Object.keys(meta.transitions).map((t) => {
      const model = u.carbonModel === MEDIAN ? centralModel(ctx, a, t) : u.carbonModel;
      return PASS.map((pt) => {
        const a2 = { ...a, carbon_pass_through: pt / 100 };
        const ctx2 = withAssumptions(ctx, meta, app.base!, a2); // pass-through is part of each loan's inputs
        const rows = creditRows(ctx2, a2, t, model);
        const { loans } = lifetime(ctx2, rows, a2, t, model);
        return portfolioLifetime(loans, excluded).get(u.scenario)?.lifetimeElBps ?? NaN;
      });
    });
  });

  const driving = $derived.by(() => {
    const ref = new Map(c.loans.filter((l) => l.scenario === TODAY_CLIMATE).map((l) => [l.id, l]));
    const today = new Map(c.rows.filter((x) => x.scenario === "baseline").map((x) => [x.id, x.grade]));
    const order = ctx.scale.grades;
    const cur = c.loans
      .filter((l) => l.scenario === u.scenario && !excluded.has(l.id) && l.eadToday > 0)
      .map((l) => {
        const gToday = today.get(l.id) ?? null;
        return {
          l,
          dEl: l.lifetimeEl - (ref.get(l.id)?.lifetimeEl ?? 0),
          gToday,
          notch: gToday && l.worstGrade ? order.indexOf(l.worstGrade) - order.indexOf(gToday) : 0,
        };
      })
      .sort((a, b) => b.dEl - a.dEl)
      .slice(0, 12);
    const ratio = (x: number) => (!Number.isFinite(x) ? "n/a" : x < 0 ? "below 0×" : x > 10 ? ">10×" : `${x.toFixed(2)}×`);
    const rows: Cell[][] = cur.map((d) => [
      { text: r.names[r.index.get(d.l.id)!] },
      `${d.gToday} → ${d.l.worstGrade}`,
      ratio(d.l.minDscr),
      share(d.l.lifetimePd),
      money(d.l.lifetimeEl, unit),
      `${Math.ceil(d.l.maturity)}`,
      money(d.dEl, unit),
    ]);
    const flagged = cur.map((d, i) => (d.notch >= 2 || d.l.minDscr < 1 ? i : -1)).filter((i) => i >= 0);
    return { rows, flagged };
  });

  const basis = $derived.by(() => {
    const sc = meta.scenarios[u.scenario];
    const priced = c.rows.filter((x) => x.scenario === u.scenario && x.horizon === u.horizon);
    const byRegion = new Map<string, number>();
    for (const x of priced) if (!byRegion.has(x.loan.region)) byRegion.set(x.loan.region, x.carbonPrice);
    const priceNote = priced.some((x) => x.carbonPrice > 0)
      ? `${[...byRegion].map(([reg, p]) => `${reg} ${Math.round(p)}`).join(", ")} ${meta.priceUnit}`
      : "";
    const out = [
      `Physical: ${SCENARIO_NAMES[u.scenario]} reaches ${sc.warming} by 2100 (IPCC AR6 best estimate): ${sc.ngfs}.`,
      "Physical hazards in the numbers: riverine and coastal flood, tropical cyclone wind (damage), and flood, heat and drought downtime for power plants. Wildfire and hail are screening levels only.",
      `Transition: ${transName}, NGFS Climate Scenarios Phase 5 (Nov 2024), ` +
        (u.transition === NONE
          ? "no carbon price."
          : (u.carbonModel === MEDIAN ? `${c.model} model, the run with the median lifetime loss for this portfolio` : `${u.carbonModel} model`) +
            "." +
            (priceNote ? ` Carbon price in ${u.horizon}: ${priceNote}.` : "")),
      `Annual cost = expected damage (net of insurance) + downtime × earnings lost per day offline + transition cost: carbon after pass-through (${u.passContract}% on the ${u.contracted}% of output sold under long-term contracts, ${u.passMarket}% on open-market sales)` +
        (volume
          ? ", plus margin lost as fossil plants follow their fuel's NGFS generation (capped at today's output; " +
            (u.outputResponse === "oldest_first"
              ? "plants close oldest first by commissioning year within their national fleet; plants with no year follow the fleet average"
              : "every plant runs less by the same share") +
            "; any plant that stops covering its fixed costs retires)."
          : " (plants keep today's output)."),
      `Collateral haircut = annual cost capitalised over ${u.life} years at ${u.discount.toFixed(1)}%.`,
      `Loans without a loan_amount are sized to the lower of ${(u.ltv * 100).toFixed(0)}% LTV and a ${u.sizing.toFixed(2)}× DSCR (${u.tenor}-year tenor, ${u.rate.toFixed(1)}% interest).`,
      constant
        ? `Constant book: loans are refinanced at maturity instead of repaid, so each stays at its full amount to ${CONSTANT_BOOK_END} unless it defaults; defaulted loans are not replaced. Each year's loss is survival × PD × LGD × the full loan, discounted at the loan rate.`
        : "Loans amortise with level payments from today (or loan_start_year). Horizon figures cover loans still outstanding then. Lifetime expected loss follows each loan year by year to repayment: costs interpolated between horizons (transition on the NGFS five-year grid), that year's PD and LGD on the balance owed, compounded for survival and discounted at the loan rate.",
      "Plant downtime follows WRI's published curves for thermal power plants (Luo et al., 2023); cyclone damage follows Eberenz et al. (2021).",
      "Climate-adjusted ratings are DSCR-implied (the year's DSCR on the master scale), not agency ratings. The master scale is illustrative; replace it with your institution's own ratings and PDs.",
    ];
    if (excluded.size) out.push(`${excluded.size} assets flagged for review are excluded from totals (toggle in the assumptions panel).`);
    return out;
  });

  const names = { ...SCENARIO_NAMES, [TODAY_CLIMATE]: "Today's Climate" };
</script>

<Tiles items={tiles} />
{#if u.nerd}
  <Panel title="The Figures Above, Step by Step" aside="Nerd mode" icon="sigma" maths={["lifetime", "cost", "transition"]}>
    <p class="note">How the six figures above are computed, from the answer down.</p>
  </Panel>
{/if}

<Panel
  maths={["pd", "migration"]}
  title="Climate-Adjusted Ratings"
  aside={anyLive ? `Today → ${scenWord}` : `Today → worst before repayment, ${SCENARIO_NAMES[u.scenario]}`}
  icon="stairs"
>
  <Migration grades={ctx.scale.grades} table={migTable} caption="Loans by rating today (rows) and in the scenario (columns)" />
  <p class="note">
    {#if anyLive}
      Loans still outstanding in {u.horizon}. Grey: rating unchanged. Red: downgraded. Green: upgraded. <Rich text={ratingNote} />
    {:else}
      Today's loans are all repaid by {repaidBy}, before {u.horizon}, so this shows each loan's rating today against its worst rating
      in any year before repayment ({transWord}). Grey: never downgraded. Red: downgraded at some point. <Rich text={ratingNote} />
    {/if}
  </p>
  <details class="more">
    <summary>Master Scale</summary>
    <Ledger
      caption="Master scale"
      headers={["Rating", "Average-Year [[dscr|DSCR]]", "One-Year [[pd|PD]]", "Moody's Rating"]}
      numeric={[2]}
      rows={meta.masterScale.map((g) => [
        g.grade,
        g.minDscr === null ? "below 1.00×" : `${g.minDscr.toFixed(2)}× and above`,
        `${(g.pd * 100).toFixed(2)}%`,
        g.moodys,
      ])}
    />
    <p class="note">
      PD: Moody's average one-year default rate for the matching rating, 1983–2006 (Corporate Default and Recovery Rates,
      1920–2006, Exhibit 25). DSCR thresholds are a judgement. Recovery is calibrated to the 79.5% average ultimate recovery of
      project finance bank loans (Moody's, 1983–2018).
    </p>
  </details>
</Panel>

<Panel
  maths={["ead", "lifetime"]}
  title="Expected Credit Loss by Year"
  aside="{constant ? `Book held constant to ${CONSTANT_BOOK_END}` : "Today's loans as they run off"}, {transWord}"
  icon="trend"
>
  <Legend
    items={[
      { label: "Today's Climate", color: BASELINE, dashed: true },
      { label: "SSP2-4.5", color: SCENARIO_COLOURS.ssp245 },
      { label: "SSP5-8.5", color: SCENARIO_COLOURS.ssp585 },
    ]}
  />
  <Chart label="Expected credit loss in each year, by scenario" make={(w) => annualLoss(paths, w, { names, reference: TODAY_CLIMATE, unit })} />
  <p class="note">
    {constant
      ? "Each year: probability the loan defaults that year (having survived so far) × LGD × the full loan, refinanced at maturity instead of repaid. Balances do not fall, so changes over time come from climate, transition and earlier defaults, not repayment."
      : "Each year: probability the loan defaults that year (having survived so far) × LGD × the balance still owed. Balances fall as loans amortise, so losses fade as they are repaid."}
    Dashed: today's physical climate and no transition.
  </p>
</Panel>

<Panel
  maths={["sensitivity", "ngfs_model", "transition"]}
  title="Transition Sensitivity"
  aside="{constant ? 'Expected loss to 2080' : 'Lifetime expected credit loss'}, bps, {SCENARIO_NAMES[u.scenario]} physical"
  icon="grid"
>
  {#if unit !== "USD"}
    <p class="note warn">
      Carbon prices are in 2024 USD per tonne; this portfolio is in {unit}. Convert them before reading transition figures.
    </p>
  {/if}
  <HeatTable
    caption="Lifetime expected credit loss in bps by NGFS scenario (rows) and pass-through under contracts (columns)"
    rows={Object.values(meta.transitions).map((t) => t.replace("NGFS ", ""))}
    cols={PASS.map((p) => `${p}% Under Contracts`)}
    values={sensitivity}
    format={(v) => Math.round(v).toLocaleString("en-US")}
    scale="table"
  />
  <p class="note">
    Rows: NGFS scenario. Columns: share of carbon cost recovered on contracted sales, with open-market sales at {u.passMarket}%
    and {u.contracted}% of output under contracts (assumptions panel). Brighter is worse. Lifetime loss depends on timing as
    well as severity: a shock that arrives after most of a loan is repaid costs less.
    {volume
      ? "Plants run less as their fuel's generation falls, so pass-through cannot protect them from lost output or retirement."
      : "Plants keep today's output, so only the carbon cost counts."}
  </p>
</Panel>

<Panel maths={["lifetime"]} title="Loans Driving the Change" aside="Largest increase in lifetime expected loss, {SCENARIO_NAMES[u.scenario]} + {transWord}" icon="list">
  <Ledger
    caption="Loans driving the change"
    headers={["Asset", "Rating", "Lowest DSCR", "Default Prob.", "Lifetime EL", "Matures", "Δ EL"]}
    numeric={[2, 3, 4, 5, 6]}
    rows={driving.rows}
    flagged={driving.flagged}
    tight
    minWidth={620}
  />
  <p class="note">
    Over each loan's remaining life. Rating: today → the worst climate-adjusted rating before repayment. Lowest DSCR: the worst
    average year. Default Prob.: chance of default before the loan is repaid. Δ EL: lifetime expected loss above the same loan
    at today's climate. Red: downgraded two notches or more, or DSCR below 1.0× in some year.
  </p>
</Panel>

<Panel maths={["loan", "dscr", "lgd"]} title="Basis" icon="info">
  <ul class="basis">
    {#each basis as b}<li>{b}</li>{/each}
  </ul>
</Panel>

<style>
  .more {
    margin-top: 12px;
    border: 1px solid var(--line);
    border-radius: var(--r-control);
    padding: 0 12px;
  }
  .more summary {
    cursor: pointer;
    padding: 9px 0;
    font-size: var(--t-sm);
    color: var(--ink-2);
  }
  .more[open] {
    padding-bottom: 10px;
  }
  .warn {
    color: var(--critical);
    margin: 0 0 8px;
  }
  .basis {
    margin: 0;
    padding-left: 18px;
    font-size: var(--t-sm);
    line-height: 1.6;
    color: var(--ink-2);
  }
  .basis li + li {
    margin-top: 6px;
  }
</style>
