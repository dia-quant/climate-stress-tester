<script lang="ts">
  import { onDestroy } from "svelte";
  // @ts-expect-error plain JS module
  import { Globe } from "../lib/globe/globe.js";
  import "../lib/globe/globe.css";
  import type { GlobeLayer } from "../lib/globe/layers";

  let {
    n,
    land,
    holdings,
    layers,
    tab,
  }: {
    n: number;
    land: string;
    holdings: { lat: number[]; lon: number[]; name: string[]; center: [number, number] };
    layers: Record<string, GlobeLayer>;
    tab: string;
  } = $props();

  let root: HTMLDivElement;
  let globe: { setData: (d: unknown) => void; show: (t: string) => void; destroy: () => void } | null = null;

  onDestroy(() => globe?.destroy());

  // Created on first data; later data and tab changes go to the same globe, so rotation is kept.
  $effect(() => {
    const data = { n, land, holdings, layers, default: "Dashboard" };
    globe ??= new Globe(root);
    globe!.setData(data);
  });
  $effect(() => {
    const t = tab;
    globe?.show(t);
  });
</script>

<div class="globe-root" bind:this={root}></div>
