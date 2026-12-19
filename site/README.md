# Climate Stress Tester: website

A static version of the dashboard for GitHub Pages: it loads instantly, needs no server and works on phones.
The Streamlit app (`app/`) stays as the lab for uploading your own portfolio and for adaptation what-ifs.

- **Physical results** come from the Python engine: `scripts/export_site_data.py` runs it for the included
  portfolios and every flood-defence setting and writes compact JSON to `public/data/`.
- **Credit** runs in the browser (`src/lib/credit.ts`, a line-for-line port of `stresstest/credit.py` and
  `stresstest/transition.py`), so every credit assumption stays live. `tests/credit.test.ts` checks it against
  golden outputs from Python for seven assumption sets on both portfolios.
- **Globe**: plain WebGL (`src/lib/globe/`), with a layer per tab and a dither transition between them.

```bash
python scripts/export_site_data.py   # from the repo root: data and golden test files
cd site
npm install
npm run dev                          # local preview
npm test && npm run check            # parity tests, type and accessibility lint
npm run build                        # static site in dist/
```

`.github/workflows/pages.yml` does the same on every push to the `site` branch and publishes `dist/`. It never
touches `main`, which the Streamlit app deploys from.
