<script lang="ts">
  import { marked } from "marked";
  import { app } from "../lib/state.svelte";

  const REPO_BLOB = "https://github.com/dia-quant/climate-stress-tester/blob/main";
  // The methodology and limitations are the repo's own documents; repo-relative links point at GitHub and
  // repo-relative images (which cannot resolve here) are dropped.
  const html = $derived.by(() => {
    const m = app.meta!;
    const fix = (md: string) =>
      md
        .replace(/^\s*!\[[^\]]*\]\([^)]*\)\s*$/gm, "")
        .replace(/\]\(\.\.\/([^)]+)\)/g, `](${REPO_BLOB}/$1)`)
        .replace(/\]\((?!https?:|#)([^)]+)\)/g, `](${REPO_BLOB}/$1)`);
    return marked.parse(fix(m.methodMarkdown) + "\n\n" + fix(m.limitsMarkdown), { async: false }) as string;
  });
</script>

<article class="prose">{@html html}</article>

<style>
  .prose {
    background: var(--panel);
    border: 1px solid var(--rule);
    border-radius: var(--r-panel);
    padding: 22px 26px 28px;
    font-size: var(--t-md);
    line-height: 1.65;
    max-width: 100%;
  }
  .prose :global(h2) {
    font-size: var(--t-xl);
    margin: 28px 0 10px;
  }
  .prose :global(h2:first-child) {
    margin-top: 0;
  }
  .prose :global(p),
  .prose :global(li) {
    color: #d3d7de;
  }
  .prose :global(li) {
    margin: 4px 0;
  }
  .prose :global(strong) {
    color: var(--ink);
  }
  .prose :global(code) {
    font-size: 0.88em;
    background: var(--raised);
    border-radius: 5px;
    padding: 1px 5px;
  }
  .prose :global(pre) {
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: var(--r-tile);
    padding: 14px 16px;
    overflow-x: auto;
    font-size: 12.5px;
    line-height: 1.5;
  }
  .prose :global(pre code) {
    background: none;
    padding: 0;
    font-size: inherit;
  }
  .prose :global(table) {
    border-collapse: collapse;
    width: 100%;
    font-size: var(--t-sm);
    display: block;
    overflow-x: auto;
  }
  .prose :global(th),
  .prose :global(td) {
    border-bottom: 1px solid var(--line);
    padding: 6px 12px 6px 0;
    text-align: left;
  }
  @media (max-width: 640px) {
    .prose {
      padding: 16px;
      font-size: var(--t-sm);
    }
    .prose :global(pre) {
      font-size: 11px;
    }
  }
</style>
