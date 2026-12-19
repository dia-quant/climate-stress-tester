// Scroll-in "construction" animations: each element animates once, the first time it comes into view.
// With reduced motion, nothing animates.

const REDUCED = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const pending = new WeakMap<Element, () => void>();
let io: IntersectionObserver | null = null;

function observer(): IntersectionObserver {
  io ??= new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        const run = pending.get(e.target);
        pending.delete(e.target);
        io!.unobserve(e.target);
        run?.();
      }
    },
    { threshold: 0.18, rootMargin: "0px 0px -6% 0px" },
  );
  return io;
}

/** Call ``run`` once when ``el`` first scrolls into view (immediately with reduced motion: run is skipped). */
export function onReveal(el: Element, run: () => void): () => void {
  if (REDUCED()) return () => {};
  pending.set(el, run);
  observer().observe(el);
  return () => {
    pending.delete(el);
    io?.unobserve(el);
  };
}

const EASE = "cubic-bezier(.2,.7,.2,1)";

/** Draw an Observable Plot chart: grid first, lines trace, areas wipe, bars grow, points pop, labels last. */
export function buildChart(svg: Element) {
  const marks = (name: string) => [...svg.querySelectorAll(`[data-mark="${name}"]`)];
  const fade = (els: Element[], delay: number, dur = 400) =>
    els.forEach((g) => g.animate([{ opacity: 0 }, { opacity: 1 }], { duration: dur, delay, easing: EASE, fill: "backwards" }));
  fade([...svg.querySelectorAll('[data-mark^="axis"], [data-mark^="grid"], [data-mark="rule"]')], 0, 350);
  for (const g of marks("area"))
    g.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)" }], { duration: 1000, delay: 120, easing: EASE, fill: "backwards" });
  for (const path of marks("line").flatMap((g) => [...g.querySelectorAll("path")])) {
    const len = (path as SVGPathElement).getTotalLength?.() ?? 0;
    if (!len) continue;
    path.animate([{ strokeDasharray: `${len}`, strokeDashoffset: `${len}` }, { strokeDasharray: `${len}`, strokeDashoffset: "0" }], {
      duration: 1000,
      delay: 120,
      easing: EASE,
      fill: "backwards",
    });
  }
  marks("bar")
    .flatMap((g) => [...g.querySelectorAll("rect")])
    .forEach((r, i) => {
      (r as SVGElement).style.transformBox = "fill-box";
      (r as SVGElement).style.transformOrigin = "left center";
      r.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 700, delay: 100 + i * 35, easing: EASE, fill: "backwards" });
    });
  marks("dot")
    .flatMap((g) => [...g.querySelectorAll("circle")])
    .forEach((c, i, all) => {
      (c as SVGElement).style.transformBox = "fill-box";
      (c as SVGElement).style.transformOrigin = "center";
      const at = all.length > 1 ? (i % Math.ceil(all.length / 2)) / Math.ceil(all.length / 2) : 0;
      c.animate([{ transform: "scale(0)" }, { transform: "scale(1)" }], { duration: 320, delay: 200 + at * 850, easing: "cubic-bezier(.3,1.6,.5,1)", fill: "backwards" });
    });
  fade([...marks("tick"), ...marks("text")], 900, 400);
}

/** Bring up heat-map blocks in order of concentration: faint first, the most intense last. */
export function buildCells(cells: HTMLElement[], value: (el: HTMLElement) => number) {
  const ranked = [...cells].sort((a, b) => value(a) - value(b));
  const n = Math.max(ranked.length - 1, 1);
  ranked.forEach((el, k) =>
    el.animate(
      [
        { opacity: 0, transform: "translateY(8px) scale(.9)" },
        { opacity: 1, transform: "none" },
      ],
      { duration: 420, delay: (k / n) * 750, easing: EASE, fill: "backwards" },
    ),
  );
}

/** Svelte action: heat-map cells (``td[data-v]``) build up by value the first time the table is seen. */
export function revealCells(node: HTMLElement) {
  return {
    destroy: onReveal(node, () => {
      const cells = [...node.querySelectorAll<HTMLElement>("[data-v]")];
      buildCells(cells, (el) => Number(el.dataset.v) || 0);
    }),
  };
}

/** Svelte action: bars (``[data-grow]``) grow from their start the first time they are seen. */
export function revealBars(node: HTMLElement) {
  return {
    destroy: onReveal(node, () => {
      node.querySelectorAll<HTMLElement>("[data-grow]").forEach((el, i) =>
        el.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], {
          duration: 650,
          delay: i * 60,
          easing: EASE,
          fill: "backwards",
        }),
      );
    }),
  };
}
