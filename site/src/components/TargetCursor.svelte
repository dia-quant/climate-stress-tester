<script lang="ts">
  // A targeting reticle for the dashboard pane (desktop pointer only): a dot under the pointer framed by four
  // corner brackets that turn slowly, then lock onto whatever you can inspect (tiles, figures, rows, cells,
  // tabs, buttons). On a flagged or alert figure the brackets turn coral. Form fields keep the system cursor.
  import { onDestroy } from "svelte";

  let { region }: { region: HTMLElement | undefined } = $props();

  const TARGETS =
    'button:not(:disabled), a[href], summary, [role="tab"], .tile, .kpi, tbody tr, td[data-v], .segbar, .legend li, .chip';
  const NATIVE = "input, select, textarea, [contenteditable], .tip-pop";

  let root: HTMLDivElement;
  let visible = $state(false);
  let alert = $state(false);
  let locked = $state(false);
  let pressed = $state(false);

  // Animated state: pointer, bracket box (centre, size) and rotation.
  let px = 0, py = 0;
  let bx = 0, by = 0, bw = 30, bh = 30, angle = 0;
  let target: Element | null = null;
  let raf = 0;
  let active = false;

  function frame() {
    let tx = px, ty = py, tw = 30, th = 30;
    if (target && target.isConnected) {
      const r = target.getBoundingClientRect();
      tx = r.left + r.width / 2;
      ty = r.top + r.height / 2;
      tw = r.width + 10;
      th = r.height + 10;
    }
    const k = target ? 0.22 : 0.3;
    bx += (tx - bx) * k;
    by += (ty - by) * k;
    bw += (tw - bw) * 0.2;
    bh += (th - bh) * 0.2;
    // Idle: a slow turn. Locked: settle level with the target. Half turns only (the four brackets look the same
    // at 0 and 180 degrees); settling to a quarter turn would stand a wide row's frame on its end.
    angle = target ? angle + ((Math.round(angle / 180) * 180 - angle) * 0.2) : (angle + 0.6) % 360;
    root.style.setProperty("--px", `${px}px`);
    root.style.setProperty("--py", `${py}px`);
    root.style.setProperty("--bx", `${bx}px`);
    root.style.setProperty("--by", `${by}px`);
    root.style.setProperty("--bw", `${bw}px`);
    root.style.setProperty("--bh", `${bh}px`);
    root.style.setProperty("--rot", `${angle}deg`);
    raf = requestAnimationFrame(frame);
  }

  function pick(el: Element | null) {
    const t = el?.closest(TARGETS) ?? null;
    if (t && region && !region.contains(t)) return null;
    // Very large targets (a whole table body row block) are fine; whole panels are not targets.
    return t;
  }

  function move(e: PointerEvent) {
    if (e.pointerType !== "mouse") return;
    px = e.clientX;
    py = e.clientY;
    const el = e.target as Element;
    const native = !!el.closest?.(NATIVE);
    visible = !native;
    region?.classList.toggle("cursor-native", native);
    const t = native ? null : pick(el);
    if (t !== target) {
      if (!target) angle %= 360;
      target = t;
      locked = !!t;
      alert = !!t && (t.matches(".alert, .flagged, tr.flagged, .s-critical") || !!t.closest(".alert, tr.flagged"));
    }
    if (!active) {
      active = true;
      bx = px;
      by = py;
      raf = requestAnimationFrame(frame);
    }
  }
  function leave() {
    visible = false;
    target = null;
    locked = false;
    active = false;
    cancelAnimationFrame(raf);
  }
  const down = () => (pressed = true);
  const up = () => (pressed = false);

  $effect(() => {
    const el = region;
    if (!el) return;
    const fine = matchMedia("(pointer: fine)").matches;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!fine || reduced) return;
    el.classList.add("cursor-on");
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    el.addEventListener("pointerdown", down);
    window.addEventListener("pointerup", up);
    return () => {
      el.classList.remove("cursor-on", "cursor-native");
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
      el.removeEventListener("pointerdown", down);
      window.removeEventListener("pointerup", up);
      leave();
    };
  });
  onDestroy(() => cancelAnimationFrame(raf));
</script>

<div class="cursor" class:on={visible} class:locked class:alert class:pressed bind:this={root} aria-hidden="true">
  <div class="frame">
    <span class="c tl"></span><span class="c tr"></span><span class="c bl"></span><span class="c br"></span>
  </div>
  <span class="dot"></span>
</div>

<style>
  .cursor {
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 60;
    overflow: hidden;
    opacity: 0;
    visibility: hidden;
    transition:
      opacity 160ms,
      visibility 0s 160ms;
    --c: rgba(236, 238, 242, 0.92);
  }
  .cursor.on {
    opacity: 1;
    visibility: visible;
    transition: opacity 160ms;
  }
  .cursor.alert {
    --c: #ff7a6b;
  }
  .dot {
    position: absolute;
    left: 0;
    top: 0;
    width: 6px;
    height: 6px;
    margin: -3px 0 0 -3px;
    border-radius: 50%;
    background: var(--accent);
    transform: translate(var(--px), var(--py)) scale(var(--s, 1));
    box-shadow: 0 0 0 1.5px rgba(12, 14, 18, 0.9);
  }
  .pressed .dot {
    --s: 0.6;
  }
  .frame {
    position: absolute;
    left: 0;
    top: 0;
    width: var(--bw);
    height: var(--bh);
    transform: translate(calc(var(--bx) - var(--bw) / 2), calc(var(--by) - var(--bh) / 2)) rotate(var(--rot));
  }
  .c {
    position: absolute;
    width: 10px;
    height: 10px;
    border: 2px solid var(--c);
    transition: border-color 160ms;
  }
  .locked .c {
    width: 12px;
    height: 12px;
  }
  .pressed .c {
    width: 8px;
    height: 8px;
  }
  .tl {
    left: 0;
    top: 0;
    border-right: none;
    border-bottom: none;
    border-top-left-radius: 3px;
  }
  .tr {
    right: 0;
    top: 0;
    border-left: none;
    border-bottom: none;
    border-top-right-radius: 3px;
  }
  .bl {
    left: 0;
    bottom: 0;
    border-right: none;
    border-top: none;
    border-bottom-left-radius: 3px;
  }
  .br {
    right: 0;
    bottom: 0;
    border-left: none;
    border-top: none;
    border-bottom-right-radius: 3px;
  }
  /* The system cursor gives way to the reticle in the dashboard pane, except over form fields. */
  :global(.cursor-on),
  :global(.cursor-on *) {
    cursor: none !important;
  }
  :global(.cursor-on.cursor-native input),
  :global(.cursor-on.cursor-native select),
  :global(.cursor-on.cursor-native textarea),
  :global(.cursor-on input),
  :global(.cursor-on select),
  :global(.cursor-on textarea) {
    cursor: auto !important;
  }
  :global(.cursor-on input[type="range"]),
  :global(.cursor-on select) {
    cursor: pointer !important;
  }
</style>
