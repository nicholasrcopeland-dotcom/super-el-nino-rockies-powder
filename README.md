# Super El Niño, Global Warming & Colorado Rockies Powder
### An Empirical, Ambiguity-Preserving Analysis for Winter Park, Vail & Breckenridge

This repository contains the complete, reproducible data, scripts, pre-run and post-run execution graphs, provenance records, and interactive visual dashboard investigating four interconnected questions using **public NOAA CPC (1950–2026)** and **USDA NRCS SNOTEL (1981–2026)** datasets:

1. **Is "Super El Niño" caused by global warming?**
2. **Was last season (Winter 2025–26 / WY 2026) truly one of the worst snow seasons in the Winter Park–Vail–Breckenridge triangle** (anti-bias verification)?
3. **Does the developing 2026–27 strong/super El Niño mean "lots of powder" in this triangle?**
4. **How does going from one of the worst seasons to one of the best seasons physically and statistically add up?**

---

## Interactive Dashboards, Provenance & Graphs

- **Plain-English Rockies Report (Phase 1 + 2, layman-distilled):** [`REPORT.md`](REPORT.md)
- **Plain-English Climate Feedback Loops Report (Phase 3, validating global warming):** [`FEEDBACK_LOOPS.md`](FEEDBACK_LOOPS.md)
- **Interactive Visual Hubs (GitHub Pages):** [Phase 1 Hub](https://nicholasrcopeland-dotcom.github.io/super-el-nino-rockies-powder/) · [Phase 2 Deep-Dive Hub](https://nicholasrcopeland-dotcom.github.io/super-el-nino-rockies-powder/outputs/phase2_hub.html) · [Phase 3 Climate Feedbacks Hub](https://nicholasrcopeland-dotcom.github.io/super-el-nino-rockies-powder/outputs/phase3_hub.html)
- **Pre-Run & Post-Run Graphs (Phases 1–3):**
  - Phase 1: [`pre_run_goal.html`](graphs/pre_run_goal.html) → [`post_run_goal.html`](graphs/post_run_goal.html)
  - Phase 2: [`phase2_pre_run_goal.html`](graphs/phase2_pre_run_goal.html) → [`phase2_post_run_goal.html`](graphs/phase2_post_run_goal.html)
  - Phase 3: [`phase3_pre_run_goal.html`](graphs/phase3_pre_run_goal.html) → [`phase3_post_run_goal.html`](graphs/phase3_post_run_goal.html)
- **Data Provenance & Live Hash-Chained Audit Logs:** [`records/DATA_PROVENANCE.md`](records/DATA_PROVENANCE.md) · [`records/run_record.json`](records/run_record.json) · [`records/phase2_events.jsonl`](records/phase2_events.jsonl) · [`records/phase3_events.jsonl`](records/phase3_events.jsonl)
- **Intermediate Colab Log:** [`intermediate/colab_run_log.txt`](intermediate/colab_run_log.txt)

---

## Key Empirical Findings (Summary — No Oversimplification)

### 1. Super El Niño & Global Warming — Warranted Ambiguity
![NOAA CPC ONI 1950-2026](outputs/fig1_oni_super_elnino.png)
- **Current state (Dec 10, 2026 NOAA CPC Advisory):** Strong-to-very-strong El Niño underway (`Niño-3.4 = +2.3°C`, `Niño-3 = +3.6°C`, `Niño-1+2 = +5.0°C`; >81% odds of persisting Jan–Mar 2027).
- **Small-$N$ observational ceiling (1950–2026, 77 winters):** Only 3 completed Super El Niños (`>= +2.0°C`: WY 1983, 1998, 2016) plus near-Super 2024 (`+1.99°C`). Split-half counts (1950–1987 vs. 1988–2026) are `1 vs. 2` (Fisher $p = 1.00$); DJF variance ratio is `1.31x` (10,000-iteration permutation $p = 0.195$).
- **Baseline drift (Why NOAA switched from ONI to RONI):** Background ocean warming inflates fixed-baseline ONI; NOAA's Relative ONI (`RONI`) subtracts the $20^\circ	ext{S}	ext{–}20^\circ	ext{N}$ tropical mean SST anomaly to isolate true Pacific-gradient El Niño dynamics.
- **Model vs. observation tension:** IPCC AR6 has high confidence that warming amplifies El Niño rainfall/heat impacts, and most CMIP6 models project more frequent extreme Eastern-Pacific El Niños — yet recent decades of observations show an eastern Pacific "cold tongue" strengthening trend that models struggle to reproduce.

### 2. Anti-Bias Check: Winter 2025–26 (WY 2026) Was Literally #1 Worst in 46 Years
![WY 2026 Anti-Bias Verification](outputs/fig2_wy2026_verification.png)
- Across all **8 NRCS SNOTEL stations** triangulating **Winter Park, Vail, and Breckenridge** (`Berthoud Summit`, `Vail Mountain`, `Copper Mountain`, `Hoosier Pass`, `Fremont Pass`, `Grizzly Peak`, `Lake Eldora`, `Independence Pass`), **WY 2026 ranked #1 worst out of 46 years (1981–2026)**:
  - **49.1% of 1991–2020 median peak SWE** (worse than 2002 at 58.6% and 1981 at 59.5%).
  - **27.0% of median April 1 SWE** (Vail Mountain collapsed to `0.4"` = **2.1%** on April 1).
  - Driven by dry ENSO-Neutral ridging (`DJF ONI = -0.39°C`) plus **+5.4°F DJF** and **+9.7°F March** anomalies (33.2°F March mean at ~10,800 ft → `-3.06"` March SWE meltout).
  - Leave-one-station-out check: dropping *any* single station keeps WY 2026 in **48.2%–49.6%**.

### 3. Does El Niño Mean "Lots of Powder" in Winter Park–Vail–Breckenridge?
![Rockies ENSO Dipole Hinge](outputs/fig3_enso_dipole_and_powder.png)
- **The Rockies ENSO Dipole Hinge (1981–2026):**
  - **Northern Rockies (MT / NW WY):** $r = -0.314$ ($p = 0.033$, $R^2 = 9.9\%$) — El Niño tilts drier (`94.0%` vs. La Niña `108.5%`).
  - **Central Triangle (Winter Park–Vail–Breck):** **$r = -0.018$ ($p = 0.905$, $R^2 = 0.03\%$)** — dead-center on the hinge. **99.97% of interannual SWE variance is non-ENSO weather.**
  - **Southern Rockies (San Juans / Wolf Creek / N. NM):** $r = +0.279$ ($p = 0.060$, $R^2 = 7.8\%$) — Strong/Super El Niño averages **127.1%** (up to 207.9%).
- **Leave-one-event-out sensitivity:** Strong/Super El Niño mean in the triangle is **101.4%**, but dropping **WY 1983 (127.2%)** drops the mean to **96.2%** (median **97.1%**).
- **Two real tilts that *do* help:** (a) **bust-floor protection** (none of the 6 Strong/Super El Niños since 1981 dropped below `88.8%` peak SWE) and (b) a **stronger March–April spring surge** (`+4.47"` SWE gain vs. `+2.34"` in Neutral).

### 4. Worst-to-Best Whiplash — Zero Year-to-Year Memory
![Whiplash and Transition Matrix](outputs/fig4_whiplash_and_sensitivity.png)
- Lag-1 interannual peak SWE autocorrelation in the triangle is **$r_1 = +0.119$ ($p = 0.436$, 95% CI `[-0.211, +0.425]`)** — snowpack resets to zero every October.
- After a bottom-quartile (Q1, `<87.2%`) bust, **53%** of next winters rebound above median (36% to Q3, **17% straight to Q4 top-25%** — e.g., `2002 → 2003` and `2018 → 2019`).

---

## How to Reproduce Everything Yourself

### Option A: Run Locally (Python 3.10+)
```bash
git clone https://github.com/nicholasrcopeland-dotcom/super-el-nino-rockies-powder.git
cd super-el-nino-rockies-powder
pip install -r requirements.txt
python colab_research_worker.py
```
This fetches live public data directly from NOAA CPC (`oni.ascii.txt`, `sstoi.indices`) and the USDA NRCS AWDB REST API (`wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data`), reruns all 10,000-iteration bootstrap/permutation and leave-one-out sensitivity checks, and regenerates `outputs/colab_results.json` plus all 4 figures.

### Option B: Run in Google Colab
1. Open [Google Colab](https://colab.research.google.com/) and start a new notebook (standard CPU runtime is plenty — finishes in ~75 seconds).
2. Run:
```python
!git clone https://github.com/nicholasrcopeland-dotcom/super-el-nino-rockies-powder.git
%cd super-el-nino-rockies-powder
!python colab_research_worker.py
```
3. Inspect `/content/elnino_demo_out/colab_results.json` and the 4 generated PNGs.

---

## Data Sources (100% Public)
- **NOAA CPC Oceanic Niño Index (ONI):** `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt`
- **NOAA CPC ERSSTv5 Niño 1+2 / 3 / 4 / 3.4 Indices:** `https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices`
- **USDA NRCS SNOTEL AWDB REST API:** `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data`
