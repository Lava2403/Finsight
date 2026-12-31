# FinSight — Income Tax Filing Funnel & Growth Optimization

[![Live Demo](https://img.shields.io/badge/Live%20Demo-finsight--two--psi.vercel.app-00e676?style=for-the-badge&logo=vercel&logoColor=04130b)](https://finsight-two-psi.vercel.app)

**Live Demo:** https://finsight-two-psi.vercel.app

An interactive **product analytics & growth optimization case study** analyzing a simulated **10,000-user** income tax filing funnel (AY 2026–27, Apr–Jul 2026) — featuring live SQL execution, Excel PivotTable analysis, root-cause diagnostics, A/B test sizing, simulated experiment results, and a RICE-prioritized roadmap.

> **Transparency Note:** Because proprietary tax-filing clickstreams aren't public, the user-level dataset and A/B test readout are **simulated** using deterministic Python scripts to demonstrate end-to-end product analytics rigor.

---

## Project Overview (At a Glance)

![FinSight Project Overview](docs/finsight-overview.svg)

*Want to edit or explore the flowchart? Open [`docs/finsight-overview.excalidraw`](docs/finsight-overview.excalidraw) on [excalidraw.com](https://excalidraw.com) (`File → Open`).*

---

## Key Funnel Findings

| Funnel Stage | Users | % of Visited | Step Conv % | Dropped | Drop-Off % |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 1. Visited platform | 10,000 | 100.0% | — | — | — |
| 2. Created account | 7,500 | 75.0% | 75.0% | 2,500 | 25.0% |
| 3. Entered income details *(Activation)* | 5,400 | 54.0% | 72.0% | 2,100 | 28.0% |
| **4. Uploaded documents** | **2,800** | **28.0%** | **51.9%** | **2,600** | **48.1%** |
| 5. Reviewed tax return | 2,100 | 21.0% | 75.0% | 700 | 25.0% |
| 6. Completed filing | 1,800 | 18.0% | 85.7% | 300 | 14.3% |

- **Overall Conversion:** `18.0%` | **Activation Rate:** `54.0%` | **Total Revenue:** `₹16.26L` (`₹903` avg / filing)
- **Biggest Bottleneck:** Document Upload (`48.1%` drop-off; `2,600` of `5,400` users lost)
- **Top Root Cause:** *"Unclear which documents are required"* — **42.6%** (`1,107`) of upload drops, with an **18.2%** support ticket rate among upload dropouts
- **Highest-Friction Segments:** **Mobile Web × First-Time Filers** (`67.7%` drop, `7.4%` CR), **Freelancers / Consultants** (`61.1%`), **Investors / Capital Gains** (`56.9%`), **Business Owners** (`56.1%`)

---

## Experiment Design & Simulated Readout

- **Hypothesis:** Replacing the generic upload wall with a **Personalized Document Checklist + AIS/Form 16 auto-fetch** improves Document Upload CR by ≥ `+5.0 pp`.
- **Sample Sizing (`α = 0.05`, `power = 80%`):** `1,557` users/arm (`3,114` total, min `14 days`).
- **Simulated 14-Day Readout (`n = 3,200`, 50/50 split):**
  - **Upload CR:** Control **`51.9%`** (`830/1,600`) → Treatment **`58.6%`** (`938/1,600`)
  - **Lift:** **`+6.8 pp`** (`+13.0%` rel) · **`z = 3.84`** · **`p < 0.001`** · **95% CI: `[+3.3, +10.2] pp`**
  - **Guardrails:** **4 / 4 Pass** (AIS mismatch `p = 0.92`, support tickets `−19.8%`, Review → Filing `86.1%`, median upload time `−33.6%`)
  - **Verdict:** **Ship to 100%** (projected `+174` filings / `+₹1.57L` per 10k at conservative `+5 pp` lift)

---

## Project Structure

- [`index.html`](index.html) — Interactive dashboard (HTML5, CSS3, Vanilla JS, zero build step)
- [`data/finsight_tax_funnel_10000.csv`](data/finsight_tax_funnel_10000.csv) — Full 10,000-row simulated dataset
- [`excel/FinSight_Tax_Funnel_Analysis.xlsx`](excel/FinSight_Tax_Funnel_Analysis.xlsx) — Excel workbook with **`Native_Pivot`** (PivotTable + PivotChart), live formula cross-tabs (`COUNTIF`/`COUNTIFS`/`SUMIFS`), Drop-Off Reasons, A/B Test Sizing Model, and `Raw_Data`
- [`sql/finsight_queries.sql`](sql/finsight_queries.sql) — 8 PostgreSQL / BigQuery queries (CTEs, window functions, root-cause ticket correlation, cohort seasonality, and revenue sizing)
- [`scripts/`](scripts/) — Deterministic Python generators for the dataset, base workbook, and diagram
- [`docs/`](docs/) — Editable Excalidraw flowchart (`finsight-overview.excalidraw`) + README-ready SVG (`finsight-overview.svg`)

## Run Locally

Open `index.html` directly in a browser, or serve locally:

```bash
python -m http.server 8080
```
