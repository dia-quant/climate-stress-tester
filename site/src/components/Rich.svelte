<script lang="ts">
  // Text with inline definitions: "[[key|shown text]]" or "[[key]]" becomes a Term (see lib/glossary.ts).
  import { TERMS } from "../lib/glossary";
  import Term from "./Term.svelte";

  let { text }: { text: string } = $props();
  const parts = $derived(
    text.split(/(\[\[[^\]]+\]\])/).map((p) => {
      const m = /^\[\[([^|\]]+)(?:\|([^\]]+))?\]\]$/.exec(p);
      return m ? { k: m[1], s: m[2] ?? TERMS[m[1]]?.term ?? m[1] } : { s: p };
    }),
  );
</script>

{#each parts as p}{#if "k" in p && p.k}<Term k={p.k}>{p.s}</Term>{:else}{p.s}{/if}{/each}
