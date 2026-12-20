<script lang="ts" module>
  let current: (() => void) | null = null; // only one explanation open at a time
</script>

<script lang="ts">
  // A definition that opens on hover (mouse), keyboard focus or tap, and stays open while the pointer is on it.
  // Escape or a tap elsewhere closes it. It sits in the browser's top layer (Popover API), so the scrolling
  // toolbar and the drawer cannot clip it. Screen readers get the text as the trigger's description.
  import { tick, type Snippet } from "svelte";

  let {
    children,
    content,
    kind = "term",
    label = "",
    side = "bottom",
    zone,
    onopen,
  }: {
    children?: Snippet; // the underlined word (kind "term")
    content: Snippet;
    kind?: "term" | "info";
    label?: string; // accessible name of the info button
    side?: "bottom" | "right";
    zone?: HTMLElement; // a wider area that also opens it on hover (e.g. a control's label row)
    onopen?: () => void;
  } = $props();

  const id = `tip-${Math.random().toString(36).slice(2, 9)}`;
  let btn = $state<HTMLButtonElement>();
  let pop = $state<HTMLSpanElement>();
  let open = $state(false);
  let pinned = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const GAP = 10;

  function place() {
    if (!btn || !pop) return;
    pop.style.left = "0px"; // measure at full width, not squeezed against the edge where it last sat
    pop.style.top = "0px";
    const r = btn.getBoundingClientRect();
    const vw = document.documentElement.clientWidth;
    const vh = innerHeight;
    const w = pop.offsetWidth;
    const h = pop.offsetHeight;
    let left: number;
    let top: number;
    if (side === "right" && r.right + GAP + w <= vw - 8) {
      left = r.right + GAP;
      top = Math.min(Math.max(8, r.top - 12), vh - h - 8);
    } else {
      left = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), vw - w - 8);
      top = r.bottom + GAP;
      if (top + h > vh - 8 && r.top - GAP - h >= 8) top = r.top - GAP - h;
    }
    pop.style.left = `${Math.round(left)}px`;
    pop.style.top = `${Math.round(Math.max(8, top))}px`;
  }

  function show() {
    clearTimeout(timer);
    if (open || !pop) return;
    if (current && current !== hide) current();
    current = hide;
    open = true;
    try {
      pop.showPopover?.();
    } catch {
      /* already shown */
    }
    onopen?.();
    place();
    tick().then(place); // again once the content (and its class) is in the DOM
  }
  function hide() {
    clearTimeout(timer);
    pinned = false;
    if (current === hide) current = null;
    if (!open) return;
    open = false;
    try {
      pop?.hidePopover?.();
    } catch {
      /* already hidden */
    }
  }
  const later = () => {
    if (pinned) return;
    clearTimeout(timer);
    timer = setTimeout(hide, 140);
  };
  const isMouse = (e: PointerEvent) => e.pointerType === "mouse";

  function toggle() {
    if (open && pinned) return hide();
    pinned = true;
    show();
  }

  // Hover on the wider zone (a control's label row) behaves like hover on the trigger.
  $effect(() => {
    const z = zone;
    if (!z) return;
    const enter = (e: PointerEvent) => isMouse(e) && show();
    const leave = (e: PointerEvent) => isMouse(e) && later();
    z.addEventListener("pointerenter", enter);
    z.addEventListener("pointerleave", leave);
    return () => {
      z.removeEventListener("pointerenter", enter);
      z.removeEventListener("pointerleave", leave);
    };
  });

  // While open: Escape closes, a press outside closes, scrolling or resizing keeps it beside its trigger.
  $effect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation(); // close the tip, not the dialog around it
      e.preventDefault();
      hide();
    };
    const down = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!btn?.contains(t) && !pop?.contains(t) && !zone?.contains(t)) hide();
    };
    const move = () => place();
    const grow = new ResizeObserver(move); // content that fills in later (the impact line) keeps it in place
    if (pop) grow.observe(pop);
    document.addEventListener("keydown", key, true);
    document.addEventListener("pointerdown", down, true);
    addEventListener("scroll", move, { capture: true, passive: true });
    addEventListener("resize", move);
    return () => {
      document.removeEventListener("keydown", key, true);
      document.removeEventListener("pointerdown", down, true);
      removeEventListener("scroll", move, { capture: true });
      removeEventListener("resize", move);
      grow.disconnect();
    };
  });
  $effect(() => () => clearTimeout(timer));
</script>

<button
  bind:this={btn}
  type="button"
  class="trigger {kind}"
  class:open
  aria-describedby={id}
  aria-expanded={open}
  onclick={toggle}
  onfocus={show}
  onblur={later}
  onpointerenter={(e) => isMouse(e) && !zone && show()}
  onpointerleave={(e) => isMouse(e) && !zone && later()}
>
  {#if kind === "term"}{@render children?.()}{:else}<span class="visually-hidden">{label}</span><svg
      viewBox="0 0 20 20"
      aria-hidden="true"><circle cx="10" cy="10" r="8.2" /><path d="M10 9v5M10 6.2v.1" /></svg
    >{/if}
</button><span
  bind:this={pop}
  {id}
  popover="manual"
  role="tooltip"
  class="tip-pop {kind}"
  class:shown={open}
  onpointerenter={(e) => isMouse(e) && show()}
  onpointerleave={(e) => isMouse(e) && later()}>{@render content()}</span
>

<style>
  .trigger {
    font: inherit;
    color: inherit;
    background: none;
    border: none;
    padding: 0;
    margin: 0;
    cursor: help;
    text-align: inherit;
  }
  .trigger.term {
    display: inline;
    line-height: inherit;
    letter-spacing: inherit;
    font-weight: inherit;
    text-decoration: underline dotted color-mix(in srgb, currentColor 55%, transparent);
    text-decoration-thickness: 1px;
    text-underline-offset: 3px;
  }
  .trigger.term:hover,
  .trigger.term.open {
    text-decoration-color: var(--accent);
    text-decoration-style: solid;
  }
  .trigger.info {
    padding: 2px;
    color: var(--ink-2);
    line-height: 0;
    border-radius: 50%;
    flex: none;
  }
  .trigger.info:hover,
  .trigger.info.open {
    color: var(--accent);
  }
  .trigger.info svg {
    width: 17px;
    height: 17px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
  }

  .tip-pop {
    display: none;
    position: fixed;
    inset: auto;
    margin: 0;
    z-index: 1000; /* browsers without the Popover API */
    max-width: min(300px, calc(100vw - 16px));
    padding: 11px 13px;
    background: #20252e;
    color: var(--ink);
    border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--rule));
    border-radius: 12px;
    box-shadow: 0 14px 40px rgb(0 0 0 / 0.5);
    font-family: var(--body);
    font-size: var(--t-xs);
    font-weight: 400;
    line-height: 1.5;
    text-align: left;
    white-space: normal;
    letter-spacing: normal;
    text-transform: none;
    cursor: auto;
  }
  .tip-pop.info {
    max-width: min(340px, calc(100vw - 16px));
    padding: 13px 15px;
  }
  .tip-pop.shown,
  .tip-pop:popover-open {
    display: block;
  }
  @media (prefers-reduced-motion: no-preference) {
    .tip-pop.shown {
      animation: tip-in 140ms ease-out;
    }
  }
  @keyframes tip-in {
    from {
      opacity: 0;
      transform: translateY(3px);
    }
  }
</style>
