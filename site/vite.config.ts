import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

// GitHub Pages serves the project at /climate-stress-tester/; SITE_BASE overrides it (e.g. "/" for a custom domain).
export default defineConfig({
  base: process.env.SITE_BASE ?? "/climate-stress-tester/",
  plugins: [svelte()],
  build: { target: "es2022", sourcemap: false },
  test: { include: ["tests/**/*.test.ts"] },
});
