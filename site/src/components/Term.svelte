<script lang="ts">
  // An underlined term with its one-line definition (see lib/glossary.ts).
  import type { Snippet } from "svelte";
  import { TERMS } from "../lib/glossary";
  import Tip from "./Tip.svelte";

  let { k, children }: { k: string; children?: Snippet } = $props();
  const t = $derived(TERMS[k]);
</script>

{#if t}<Tip
    >{#if children}{@render children()}{:else}{t.term}{/if}{#snippet content()}<strong class="tt">{t.term}</strong
      >{t.def}{/snippet}</Tip
  >{:else}{@render children?.()}{/if}

<style>
  .tt {
    display: block;
    font-weight: 600;
    font-size: var(--t-sm);
    margin-bottom: 3px;
  }
</style>
