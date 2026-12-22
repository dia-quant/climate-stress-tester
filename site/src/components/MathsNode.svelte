<script lang="ts">
  // One step of the maths, top down: where it sits in the pyramid, its point (with live numbers), its formulas,
  // then symbols, statistics and sources one click deeper, and the steps it rests on, which open in place.
  import { BY_ID, children, fill, nerd, path } from "../lib/nerd.svelte";
  import MathTex from "./MathTex.svelte";
  import Self from "./MathsNode.svelte";

  let { id, nested = false }: { id: string; nested?: boolean } = $props();
  const n = $derived(BY_ID.get(id)!);
  const trail = $derived(path(id));
  const kids = $derived(children(id));
  const v = $derived(nerd.values);
  let open = $state<string[]>([]);
  const toggle = (k: string) => (open = open.includes(k) ? open.filter((x) => x !== k) : [...open, k]);
</script>

<article class="node" class:nested>
  {#if !nested && trail.length > 1}
    <p class="trail" aria-label="Where this sits, from the answer down">
      {#each trail as t, i (t.id)}{#if i}<span class="sep" aria-hidden="true">›</span>{/if}<span class:here={t.id === id}>{t.title}</span>{/each}
    </p>
  {/if}
  <h3>{n.title}</h3>
  <p class="answer">{fill(n.answer, v)}</p>
  <MathTex tex={fill(n.tex, v)} />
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
        <button type="button" class="kid" aria-expanded={open.includes(k.id)} onclick={() => toggle(k.id)}>{k.title}</button>
      {/each}
    </div>
    {#each kids.filter((k) => open.includes(k.id)) as k (k.id)}<Self id={k.id} nested />{/each}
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
