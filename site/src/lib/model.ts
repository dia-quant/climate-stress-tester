// Builds the credit context for a portfolio and variant from the exported data.
import { col, type Frame } from "./frame";
import { loanBook, MasterScale, physicalInputs, type Assumptions, type Context, type Grade } from "./credit";
import { Ngfs } from "./transition";

export interface Meta {
  baseYear: number;
  horizons: string[];
  returnPeriods: number[];
  scenarios: Record<string, { warming: string; ngfs: string }>;
  protectionModes: Record<string, string>;
  transitions: Record<string, string>;
  carbonModels: Record<string, string>;
  models: string[];
  outputResponses: Record<string, string>;
  loanBooks: Record<string, string>;
  priceUnit: string;
  masterScale: Grade[];
  emissionFactors: Record<string, number>;
  creditDefaults: Assumptions;
  checks: Record<string, { title: string; description: string }>;
  ngfs: { prices: Frame; generation: Frame; ageProfile: Frame };
  methodMarkdown: string;
  limitsMarkdown: string;
  globe: { n: number; land: string };
}

export interface Base {
  name: string;
  slug: string;
  currency: string;
  coverage: string;
  variants: string[];
  defaultVariant: string;
  portfolio: Frame;
  depths: { rows: { asset_id: string; hazard: string; key: string; lo: number[]; mid: number[]; hi: number[] }[] };
  chronic: Frame | null;
  screening: Frame | null;
  snapped: Frame | null;
  heat: { totals: Frame; assets: Frame } | null;
}

export interface Variant {
  assets: Frame;
  totals: Frame;
  sources: Frame;
  review: Frame;
  protection: Frame;
  designDepths: { rows: { asset_id: string; hazard: string; key: string; rp: number | null }[] };
  quality: Frame;
  explain: Record<string, { headline: string; points: string[]; actions: string[] }[]>;
  warnings: string[];
}

let ngfsCache: Ngfs | null = null;
export function ngfsFor(meta: Meta): Ngfs {
  if (!ngfsCache) ngfsCache = new Ngfs(meta.ngfs.prices, meta.ngfs.generation, meta.ngfs.ageProfile, meta.models);
  return ngfsCache;
}

/** The same context with the loan book rebuilt for other assumptions (physical inputs are reused). */
export function withAssumptions(ctx: Context, meta: Meta, base: Base, a: Assumptions): Context {
  return { ...ctx, book: loanBook(base.portfolio, a, ctx.ngfs, meta.emissionFactors) };
}

export function context(meta: Meta, base: Base, variant: Variant, a: Assumptions): Context {
  const ngfs = ngfsFor(meta);
  const book = loanBook(base.portfolio, a, ngfs, meta.emissionFactors);
  const physical = physicalInputs(variant.assets, base.chronic, col<string>(base.portfolio, "asset_id"));
  return { book, physical, ngfs, scale: new MasterScale(meta.masterScale) };
}
