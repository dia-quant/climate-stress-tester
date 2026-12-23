<script lang="ts">
  // One step of the maths. Collapsed, it shows its title and main formula. Open, it adds where it sits in the
  // pyramid, its point (with live numbers), its other formulas, symbols, statistics and sources one click deeper,
  // and the steps it rests on. One block is open at a time: opening one closes the last, page-wide, and likewise
  // among the steps a block rests on.
  import { tick } from "svelte";
  import { BY_ID, children, fill, nerd, openBlock, path } from "../lib/nerd.svelte";
  import { nudgeScroll } from "../lib/smooth";
  import MathTex from "./MathTex.svelte";
  import Self from "./MathsNode.svelte";

  let { id, nested = false, fixed = false }: { id: string; nested?: boolean; fixed?: boolean } = $props();
  const key = `m-${Math.random().toString(36).slice(2, 9)}`; // this block on the page (ids repeat across tabs)
  const n = $derived(BY_ID.get(id)!);
  const trail = $derived(path(id));
  const kids = $derived(children(id));
  const v = $derived(nerd.values);
  // fixed: always open (the map's detail); nested: opened from a parent, so open; otherwise page-wide accordion.
  const open = $derived(fixed || nested || openBlock.key === key);
  let kid = $state<string | null>(null);
  let head = $state<HTMLElement>();
  const bodyId = `${key}-body`;

  /** Run a change that collapses content elsewhere, keeping the clicked control where it was on screen. */
  async function steady(el: HTMLElement | undefined, change: () => void) {
    const before = el?.getBoundingClientRect().top ?? 0;
    change();
    await tick();
    if (el) nudgeScroll(el.getBoundingClientRect().top - before);
  }
  const toggle = () => steady(head, () => (openBlock.key = openBlock.key === key ? null : key));
  const pick = (k: string, e: MouseEvent) =>
    steady(e.currentTarget as HTMLElement, () => (kid = kid === k ? null : k));
</script>

<article class="node" class:nested class:closed={!open}>
  {#if fixed || nested}
    <h3>{n.title}</h3>
  {:else}
    <h3>
      <button type="button" class="head" bind:this={head} aria-expanded={open} aria-controls={bodyId} onclick={toggle}>
        <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4 2.5 7.5 6 4 9.5" /></svg>
        <span>{n.title}</span>
      </button>
    </h3>
  {/if}
  <MathTex tex={fill(n.tex, v)} />
  {#if open}
    <div class="body" id={bodyId}>
      {#if !nested && trail.length > 1}
        <p class="trail" aria-label="Where this sits, from the answer down">
          {#each trail as t, i (t.id)}{#if i}<span class="sep" aria-hidden="true">›</span>{/if}<span class:here={t.id === id}>{t.title}</span>{/each}
        </p>
      {/if}
      <p class="answer">{fill(n.answer, v)}</p>
      {#each n.more as m (m.label)}
        <p class="label">{m.label}</p>
        <MathTex tex={fill(m.tex, v)} />
      {/each}
      {#if n.symbols.length || n.notes.length || n.sources.length || n.code}
        <details>
          <summary>Symbols, statistics and sources</summary>
          {#if n.symbols.length}
            <dl>
              {#each n.symbols as s (s.tex)}<dt><MathTex tex={s.tex} block={false} /></dt><dd>{s.text}</dd>{/each}
            </dl>
          {/if}
          {#if n.notes.length}<ul>{#each n.notes as t (t)}<li>{fill(t, v)}</li>{/each}</ul>{/if}
          {#if n.sources.length}<p class="label">Sources</p><ul class="src">{#each n.sources as t (t)}<li>{t}</li>{/each}</ul>{/if}
          {#if n.code}<p class="code">Code: <code>{n.code}</code></p>{/if}
        </details>
      {/if}
      {#if kids.length}
        <div class="kids">
          <span class="label">Rests on</span>
          {#each kids as k (k.id)}
            <button type="button" class="kid" aria-expanded={kid === k.id} onclick={(e) => pick(k.id, e)}>{k.title}</button>
          {/each}
        </div>
        {#if kid}{#key kid}<Self id={kid} nested />{/key}{/if}
      {/if}
    </div>
  {/if}
</article>

<style>
  .node {
    display: grid;
    grid-template-columns: minmax(0, 1fr); /* wide formulas scroll inside their box */
    gap: 6px;
    min-width: 0;
  }
  .node.nested {
    margin-top: 10px;
    padding: 12px 0 2px 14px;
    border-left: 2px solid color-mix(in srgb, var(--accent) 45%, var(--rule));
  }
  .trail {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
    display: flex;
    flex-wrap: wrap;
    gap: 2px 6px;
  }
  .trail .here {
    color: var(--accent);
    font-weight: 600;
  }
  .sep {
    color: var(--ink-2);
  }
  h3 {
    margin: 2px 0 0;
    font-size: var(--t-md);
    font-weight: 600;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    font: inherit;
    color: var(--ink);
    background: none;
    border: none;
    padding: 2px 0;
    text-align: left;
    cursor: pointer;
  }
  .head svg {
    width: 12px;
    height: 12px;
    flex: none;
    fill: none;
    stroke: var(--ink-2);
    stroke-width: 1.6;
    stroke-linecap: round;
    transition: transform 150ms;
  }
  .head[aria-expanded="true"] svg {
    transform: rotate(90deg);
  }
  .head:hover span {
    text-decoration: underline;
    text-underline-offset: 3px;
  }
  .body {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
    min-width: 0;
  }
  .answer {
    margin: 0;
    font-size: var(--t-sm);
    line-height: 1.6;
    color: var(--ink);
  }
  .label {
    margin: 6px 0 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
  details {
    margin-top: 4px;
    border-top: 1px solid var(--line);
    padding-top: 8px;
    font-size: var(--t-xs);
    color: var(--ink-2);
    line-height: 1.55;
  }
  summary {
    cursor: pointer;
    color: var(--ink);
    font-size: var(--t-sm);
  }
  dl {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 6px 14px;
    margin: 10px 0 4px;
    align-items: baseline;
  }
  dt {
    text-align: right;
  }
  dd {
    margin: 0;
  }
  ul {
    margin: 8px 0 0;
    padding-left: 18px;
    display: grid;
    gap: 4px;
  }
  .code {
    margin: 8px 0 0;
  }
  code {
    font-size: var(--t-xs);
    overflow-wrap: anywhere;
  }
  .kids {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    margin-top: 8px;
  }
  .kids .label {
    margin: 0 4px 0 0;
  }
  .kid {
    font: inherit;
    font-size: var(--t-xs);
    color: var(--ink);
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 4px 11px;
    cursor: pointer;
  }
  .kid[aria-expanded="true"] {
    border-color: var(--accent);
    color: var(--accent);
  }
</style>
