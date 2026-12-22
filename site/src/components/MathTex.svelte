<script lang="ts" module>
  // temml turns LaTeX into native MathML (readable by screen readers, no web fonts). It is loaded on first use,
  // so the site downloads it only when nerd mode is switched on.
  type Temml = { renderToString: (tex: string, o: object) => string };
  let loader: Promise<Temml> | null = null;
  const load = () =>
    (loader ??= Promise.all([import("temml"), import("../lib/maths.css")]).then(([m]) => (m.default ?? m) as Temml));
</script>

<script lang="ts">
  let { tex, block = true }: { tex: string; block?: boolean } = $props();
  let html = $state("");
  let box = $state<HTMLElement>();
  let scrolls = $state(false);

  $effect(() => {
    const t = tex;
    let live = true;
    load().then((temml) => {
      if (!live) return;
      try {
        html = temml.renderToString(t, { displayMode: block, throwOnError: false, annotate: true });
      } catch {
        html = "";
      }
    });
    return () => (live = false);
  });
  // A wide formula scrolls sideways; only then is it a keyboard stop (so it can be scrolled without a mouse).
  $effect(() => {
    void html;
    if (!box) return;
    const check = () => (scrolls = !!box && box.scrollWidth > box.clientWidth + 1);
    check();
    const ro = new ResizeObserver(check);
    ro.observe(box);
    return () => ro.disconnect();
  });
</script>

{#if block}
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <div class="tex" bind:this={box} tabindex={scrolls ? 0 : undefined} role={scrolls ? "group" : undefined} aria-label={scrolls ? "Formula, scrolls sideways" : undefined}>
    {#if html}{@html html}{:else}<code>{tex}</code>{/if}
  </div>
{:else}
  <span class="tex-inline">{#if html}{@html html}{:else}<code>{tex}</code>{/if}</span>
{/if}

<style>
  .tex {
    min-width: 0;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 4px 2px;
    color: var(--ink);
    font-size: 17px;
  }
  .tex:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
    border-radius: 6px;
  }
  .tex-inline {
    color: var(--ink);
    font-size: 15px;
  }
  .tex :global(math[display="block"]) {
    margin: 0;
    display: block math;
    text-align: left;
    justify-content: flex-start;
  }
  code {
    font-size: var(--t-xs);
    color: var(--ink-2);
    white-space: pre-wrap;
  }
</style>
