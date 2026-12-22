// Nerd mode's content: one tree with a single answer at the top, and every topic the pages ask for exists.
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import data from "../src/lib/nerd.json";

const nodes = (data as { nodes: { id: string; parent: string | null }[] }).nodes;
const ids = new Set(nodes.map((n) => n.id));

describe("nerd mode content", () => {
  it("is one tree with a single root", () => {
    expect(nodes.filter((n) => n.parent === null)).toHaveLength(1);
    for (const n of nodes) if (n.parent) expect(ids.has(n.parent), n.id).toBe(true);
    expect(ids.size).toBe(nodes.length);
  });

  it("has every topic the pages reference", () => {
    const src = resolve(__dirname, "../src");
    const files = ["App.svelte", ...readdirSync(`${src}/tabs`).map((f) => `tabs/${f}`)];
    const used = new Set<string>();
    for (const f of files) {
      const text = readFileSync(`${src}/${f}`, "utf8");
      for (const m of text.matchAll(/(?:maths|ids)=\{\[([^\]]*)\]\}/g))
        for (const s of m[1].matchAll(/"([a-z_]+)"/g)) used.add(s[1]);
    }
    expect(used.size).toBeGreaterThan(15);
    for (const id of used) expect(ids.has(id), id).toBe(true);
  });
});
