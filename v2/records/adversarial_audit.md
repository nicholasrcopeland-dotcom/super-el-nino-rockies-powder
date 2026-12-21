# Adversarial Verification Audit — `GOAL-elnino-rockies-deepcut-v2`

**Auditor:** Independent Read-Only Research Subagent (`800d0a48-5d78-4a2d-bcc2-8c82c9358457`)  
**Overall Verdict:** **PASS WITH CAVEATS** (3 PASS, 1 WARN — ready for publication with all caveats and limitations explicitly disclosed below).

---

## 1. Hash-Chain & Timestamp Integrity — **PASS**
- `records/events.jsonl` contains strictly monotonic `seq` and strictly increasing `ts_utc` timestamps.
- Every `prev_event_sha256` matches the preceding `event_sha256` starting from `GENESIS` (`8/8` verified pre-publish), and recomputing canonical-JSON SHA-256 over each payload matches `event_sha256`.
- `PRE_RUN_SEAL` (`seq=1`) precedes all node starts (`seq=2, 3`). On-disk SHA-256 digests match the logged digests for `preregistration.md`, `w1_rockies_results.json`, and `w2_paleo_climate_results.json`.
- `V2_N2b_d13c_isotope_patch` (`seq=6–7`) cleanly logged the fallback from 404'd Scripps URLs to NOAA GML/INSTAAR.

## 2. Pre-Registration Compliance (H1–H5) — **PASS (with caveats)**
- **H1 (Continuous Spatial Rockies Dipole Hinge) — PASS:** `378` valid stations across CO/WY/MT/UT/ID/NM (`16,733` station-winters; `6,077,313` daily observations). Latitude vs. $r(\text{ONI}_{\text{DJF}}, \text{Peak SWE})$: $r = -0.7878$, $R^2 = 62.06\%$, nominal $p = 3.94 \times 10^{-81}$; zero-crossing **`39.95°N`** (`95% CI [39.61°N, 40.27°N]`).
- **H2 (Strict Rolling-Origin OOS CV) — PASS:** `oni_only` FALSIFIED (`-1.62%` OOS $R^2$, $p=0.381$); `autumn_pdo_only` PASSED (`+11.21%` OOS $R^2$, $p=0.011$); `multiindex_autumn_lead_6feat` PASSED (`+11.09%`, $p=0.025$) but adds no gain over PDO-only; `multiindex_concurrent_djf_6feat` PASSED (`+25.47%`, $p=0.004$) as a **concurrent winter diagnostic only** (not pre-season forecast).
- **H3 (800k-Yr Ice-Core $\text{CO}_2$ Rate) — PASS:** `1,901` raw NOAA NCEI points; pre-industrial `173.7–298.6 ppm`; max natural 500-yr rate `4.36 ppm/century` vs. modern `167.36 ppm/century` (**`38.4×`**; `254.23` in 2015–2025).
- **H4 (Fossil-Fuel $\delta^{13}\text{C}$ Fingerprint) — PASS (span caveat):** NOAA GML/INSTAAR Mauna Loa (`n = 289` months, **`1990–2014`**): shifted `-0.595‰`, $r(\text{CO}_2, \delta^{13}\text{C}) = -0.8495$, nominal $p = 1.08 \times 10^{-81}$.
- **H5 (Monthly Lagged ENSO–Carbon Feedback) — PASS:** `n = 812` monthly pairs; lag-0 confirms prior null ($r = -0.009$, $p = 0.799$); peak at **lag = +8 months** ($r = +0.5182$, slope `+0.402 ppm/yr per +1°C ONI`).
- **Volcanic side-check caveat:** Mt. Agung (`-0.160°C`) and Mt. Pinatubo (`-0.165°C`) cooled; El Chichón (Apr 1982) shows `+0.008°C` un-residualized mean delta (despite `-0.232°C` peak dip) due to confounding by the concurrent 1982–83 Super El Niño.

## 3. Zero Future-Leakage & Overfitting Audit — **WARN**
- Single-feature `autumn_pdo_only` (`+11.21%`) slightly outperforms 6-feature autumn lead (`+11.09%`), confirming parsimony matters.
- `multiindex_concurrent_djf_6feat` (`+25.47%`) uses concurrent DJF indices and must be labeled strictly as a concurrent diagnostic, never as a pre-season forecast.

## 4. Top 3 Remaining Limitations Disclosed Openly
1. **Autocorrelation & Resolution Asymmetry:** Nominal $p$-values in `H1` (spatially correlated stations) and `H5` (overlapping 12-month growth rates) overstate effective degrees of freedom ($N_{\text{eff}}$), and `H3` compares a 66-year instrumental rate against firn-smoothed 500-yr ice-core windows.
2. **Truncated $\delta^{13}\text{C}$ Span (`1990–2014`):** The NOAA GML/INSTAAR Mauna Loa flask file ends in 2014 (logged fallback after Scripps 404).
3. **Modest Pre-Season Forecast Skill (`H2`):** Even the best pre-season predictor (`autumn_pdo_only`, `+11.21%` OOS $R^2$) reduces RMSE by only `5.8%` (`21.77 → 20.51`), leaving **~89%** of interannual Winter Park–Vail–Breckenridge variance driven by unforecastable winter weather noise.
