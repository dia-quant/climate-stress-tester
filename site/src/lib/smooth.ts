// Inertial smooth scrolling (Lenis) for desktop pointers. Phones keep native scrolling and momentum, and
// anyone who asks for reduced motion keeps the browser's own scrolling.
import Lenis from "lenis";
import "lenis/dist/lenis.css";

let lenis: Lenis | null = null;
let frame = 0;

export function startSmoothScroll(): () => void {
  const fine = matchMedia("(pointer: fine)").matches;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!fine || reduced) return () => {};
  document.documentElement.style.scrollBehavior = "auto"; // Lenis does the easing; CSS smoothing would fight it
  lenis = new Lenis({ lerp: 0.09, wheelMultiplier: 0.9, smoothWheel: true, syncTouch: false });
  const tick = (t: number) => {
    lenis?.raf(t);
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
  return () => {
    cancelAnimationFrame(frame);
    lenis?.destroy();
    lenis = null;
    document.documentElement.style.scrollBehavior = "";
  };
}

/** Scroll to an element: eased with Lenis when it runs, else the browser's own (smooth unless reduced motion). */
export function scrollToEl(el: HTMLElement) {
  if (lenis) lenis.scrollTo(el, { offset: -8, duration: 0.9 });
  else el.scrollIntoView({ block: "start" });
}

/** Pause page scrolling while a modal dialog is open. */
export function pauseSmoothScroll(paused: boolean) {
  if (!lenis) return;
  if (paused) lenis.stop();
  else lenis.start();
}

/** Move the page by dy pixels at once (used to keep a clicked header still while content above it collapses). */
export function nudgeScroll(dy: number) {
  if (!dy) return;
  if (lenis) lenis.scrollTo(window.scrollY + dy, { immediate: true, force: true });
  else window.scrollBy({ top: dy, behavior: "instant" as ScrollBehavior });
}
