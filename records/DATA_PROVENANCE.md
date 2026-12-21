# Data Provenance & Methodological Audit Manifest

This file documents the exact origin, retrieval parameters, station list, and statistical transformations behind every number and chart in this repository.

---

## 1. Upstream Public Data Sources (Fetched Live on Google Colab)

| Dataset | Agency / Authority | Exact Endpoint / URL | Coverage Retrieved | Retrieval Timestamp (UTC) |
| :--- | :--- | :--- | :--- | :--- |
| **Oceanic Niño Index (ONI)** | NOAA Climate Prediction Center (CPC) | `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt` | 922 3-month seasons; 77 Water Years (`1950–2026`) | `2026-12-21T04:35:55Z` |
| **ERSSTv5 Niño 1+2, 3, 4, 3.4 Indices** | NOAA CPC | `https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices` | 539 monthly rows (`1982–2026`) | `2026-12-21T04:35:55Z` |
| **SNOTEL Daily Snowpack & Weather** | USDA NRCS National Water and Climate Center (AWDB REST API v1) | `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data` | 14 stations × daily `WTEQ,SNWD,PREC,TAVG` (`1980-10-01` to `2026-12-20`, Water Years `1981–2026`) | `2026-12-21T04:36:00Z`–`04:37:05Z` |
| **December 2026 ENSO Advisory & RONI** | NOAA CPC ENSO Diagnostic Discussion (Dec 10, 2026) | `https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/` | Dec 2026 observed indices (`Niño-3.4 +2.3°C`, `Niño-3 +3.6°C`, `Niño-1+2 +5.0°C`) & JFM 2027 probabilities | Retrieved `2026-12-21T04:32Z` |

---

## 2. Exact USDA NRCS SNOTEL Station Registry (14 Stations)

All 14 stations were queried with `elements=WTEQ,SNWD,PREC,TAVG`, `duration=DAILY`, `beginDate=1980-10-01`, `endDate=2026-12-20`.

### Central Triangle (Winter Park – Vail – Breckenridge, Colorado — 8 Stations)
| Triplet | Station Name | Local Area | Elevation | Water Years Loaded |
| :--- | :--- | :--- | ---: | :--- |
| `335:CO:SNTL` | Berthoud Summit | Winter Park | 11,300 ft | 46 (`1981–2026`) |
| `842:CO:SNTL` | Vail Mountain | Vail | 10,290 ft | 46 (`1981–2026`) |
| `415:CO:SNTL` | Copper Mountain | Copper / Vail–Breck | 10,500 ft | 46 (`1981–2026`) |
| `531:CO:SNTL` | Hoosier Pass | Breckenridge | 11,600 ft | 46 (`1981–2026`) |
| `485:CO:SNTL` | Fremont Pass | Copper / Breck / Leadville | 11,400 ft | 46 (`1981–2026`) |
| `505:CO:SNTL` | Grizzly Peak | Loveland / A-Basin / Breck | 11,100 ft | 46 (`1981–2026`) |
| `564:CO:SNTL` | Lake Eldora | Front Range (Lower Elev Contrast) | 9,700 ft | 46 (`1981–2026`) |
| `538:CO:SNTL` | Independence Pass | Sawatch / Vail–Aspen | 10,600 ft | 46 (`1981–2026`) |

### Southern Rockies Comparison (El Niño Bullseye — 3 Stations)
| Triplet | Station Name | Local Area | Elevation | Water Years Loaded |
| :--- | :--- | :--- | ---: | :--- |
| `874:CO:SNTL` | Wolf Creek Summit | San Juans, CO | 10,930 ft | 40 (`1987–2026`) |
| `713:CO:SNTL` | Red Mountain Pass | San Juans, CO | 11,200 ft | 46 (`1981–2026`) |
| `744:NM:SNTL` | Red River Pass #2 | Northern NM | 9,850 ft | 46 (`1981–2026`) |

### Northern Rockies Comparison (El Niño Dry Tilt — 3 Stations)
| Triplet | Station Name | Local Area | Elevation | Water Years Loaded |
| :--- | :--- | :--- | ---: | :--- |
| `754:MT:SNTL` | Shower Falls | Bridger / Gallatin, MT | 8,100 ft | 46 (`1981–2026`) |
| `664:MT:SNTL` | Noisy Basin | NW Montana | 6,040 ft | 46 (`1981–2026`) |
| `822:WY:SNTL` | Togwotee Pass | Tetons / NW WY | 9,580 ft | 46 (`1981–2026`) |

---

## 3. Deterministic Statistical & Processing Specifications

- **PRNG Seed:** `np.random.default_rng(20261220)` (100% deterministic across reruns).
- **Bootstrap & Permutation Iterations:** `10,000` resamples for every 95% confidence interval (mean SWE %, powder days, Pearson $r$, lag-1 autocorrelation) and for the split-half ONI variance ratio permutation test.
- **Climatology Baseline:** `1991–2020` 30-year median peak SWE and April 1 SWE per station (matching standard WMO / NRCS normals).
- **Powder-Day Metrics:** Count of Nov–Apr days with positive daily snow-depth change $\Delta\text{SNWD} \ge 4.0\text{"}$ (`POW_4IN`) and $\ge 6.0\text{"}$ (`POW_6IN`).
- **Snow-to-Liquid Ratio (SLR):** Median of $\Delta\text{SNWD} / \Delta\text{WTEQ}$ on storm days where $\Delta\text{WTEQ} \ge 0.3\text{"}$ and $\Delta\text{SNWD} \ge 1.0\text{"}$, winsorized to `[2.0, 40.0]` to suppress sensor noise.
- **Sensitivity Audits (`N4`):**
  - Leave-one-Strong/Super-El-Niño-out across all 6 events (`1983, 1992, 1998, 2010, 2016, 2024`).
  - Leave-one-station-out across all 8 Central Triangle stations.
  - Elevation stratification (`>=11,000 ft` vs. `<11,000 ft`).

---

## 4. Where Provenance Lives in This Repository

- **`records/DATA_PROVENANCE.md`** *(this file)* — Human-readable data source, station, and methodology manifest.
- **`records/run_record.json`** — Machine-readable provenance record with Colab compute teardown receipt and **SHA-256 checksums** for every file in the repository.
- **`records/branching_and_retries.json`** — Complete audit of graph execution passes, retries, and pruned branches (`0` pruned branches on `N1–N4`; `1` transparent syntax-fix retry on `N5`).
- **`intermediate/colab_run_log.txt`** — Verbatim stdout execution log from the remote Google Colab VM.
- **`colab_research_worker.py`** — Exact executable code that fetches the upstream URLs above and reproduces `outputs/colab_results.json` and `outputs/fig1..fig4.png`.
