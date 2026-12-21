# Super El Niño, Global Warming & Colorado Rockies Powder
## Full Empirical Report (Winter Park – Vail – Breckenridge Triangle)

*Generated December 20, 2026 · Public datasets: NOAA CPC ONI & ERSSTv5 (1950–2026), USDA NRCS SNOTEL AWDB (1981–2026) · Executed remotely on Google Colab.*

---

## Setting the Baseline: What Is Actually Happening Right Now (December 2026)

According to the **December 10, 2026 NOAA Climate Prediction Center (CPC) ENSO Diagnostic Discussion**, the tropical Pacific is currently in a **historically intense El Niño** (`El Niño Advisory`):

- **Niño-3.4 = +2.3°C**, **Niño-3 = +3.6°C**, and **Niño-1+2 = +5.0°C** — a markedly **Eastern-Pacific–weighted** event (the classic "canonical" footprint, reminiscent of 1982–83 and 1997–98 rather than a purely Central-Pacific/Modoki event like 2009–10).
- NOAA places **>81% odds** on a strong-to-very-strong El Niño persisting through **January–March 2027**, and roughly **1-in-4 odds** of the **Relative Oceanic Niño Index (RONI)** reaching or exceeding `+2.5°C` for November–January.

---

## 1. Is "Super El Niño" Caused by Global Warming?

**Short honest verdict:** *Neither "yes, global warming causes Super El Niño" nor "no, it's purely natural" survives contact with the data.* This is a textbook case where **more data reveals genuine scientific ambiguity**, because three different sub-questions get mashed together in popular coverage.

![NOAA CPC ONI 1950-2026](outputs/fig1_oni_super_elnino.png)

1. **What the 77-year observational record (NOAA CPC ONI, 1950–2026) actually supports — and cannot prove:**
   - Across 77 winters (`1950–2026`), there have been only **3 completed Super El Niños** ($\text{peak ONI} \ge +2.0^\circ\text{C}$): **1982–83 (`+2.14°C`)**, **1997–98 (`+2.37°C`)**, and **2015–16 (`+2.59°C`)**, plus near-Super **2023–24 (`+1.99°C`)** and the developing **2026–27** event.
   - Splitting the modern record in half (**1950–1987 vs. 1988–2026**):
     - Super El Niños ($\ge +2.0^\circ\text{C}$): **1 vs. 2** (3 if 2026–27 locks in) → Fisher's exact $p = 1.00$.
     - Strong+ El Niños ($\ge +1.5^\circ\text{C}$): **4 vs. 5** → Fisher's exact $p = 1.00$.
     - Linear trend in winter ENSO amplitude $|\text{ONI}|$: `+0.024°C/decade` ($p = 0.417$, not statistically distinguishable from zero).
     - DJF ONI variance ratio (late half / early half): **1.31×** (10,000-iteration permutation test $p = 0.195$).
   - **Why this matters:** With $N = 3\text{–}4$ extreme events in 77 years, raw observations alone are **severely underpowered** to prove that greenhouse warming is increasing Super El Niño *frequency* over natural multi-decadal Pacific variability (Interdecadal Pacific Oscillation / PDO).

2. **The Measurement Trap (Why NOAA Switched from ONI to RONI):**
   - A huge source of public confusion is **baseline drift**. Because the global tropical oceans have warmed substantially, comparing today's Niño-3.4 sea surface temperatures to a fixed 30-year climatology automatically inflates raw ONI scores.
   - To separate *true El Niño ocean–atmosphere dynamics* (the east–west Pacific temperature gradient that drives tropical convection and jet-stream teleconnections) from *background global ocean warming*, NOAA operationally transitioned to the **Relative Oceanic Niño Index (RONI)**: subtracting the entire global tropical belt ($20^\circ\text{S}\text{–}20^\circ\text{N}$) mean SST anomaly from Niño-3.4.

3. **The Unresolved Climate-Model vs. Observation Tension (CMIP6 / IPCC AR6):**
   - **High confidence:** Natural coupled ocean–atmosphere physics (trade-wind collapse, Kelvin waves, Bjerknes feedback) still *generate* El Niño; global warming does not invent it. Equally high confidence (IPCC AR6): background warming **thermodynamically amplifies the impacts** of any El Niño — a warmer atmosphere holds ~7% more water vapor per °C (Clausius–Clapeyron), sharpening both extreme precipitation and extreme heat/rain-on-snow risks.
   - **Genuinely contested:** Most CMIP6 climate models project an *El Niño-like mean warming* and **more frequent extreme Eastern-Pacific El Niños** under high greenhouse forcing. However, real-world equatorial Pacific observations over the last ~40 years show the *opposite* mean trend — a strengthened east–west gradient with relative cooling in the eastern Pacific **"cold tongue"** that most CMIP6 models fail to reproduce.

---

## 2. Anti-Bias Check: Was Last Season (Winter 2025–26) Really One of the Worst?

**Verdict:** Your friend's anecdote is **not** recency bias or exaggeration. Raw USDA NRCS SNOTEL data across all **8 stations triangulating Winter Park, Vail, and Breckenridge** (46 Water Years, `1981–2026`) shows it was **literally #1 worst on record**:

![WY 2026 Anti-Bias Verification](outputs/fig2_wy2026_verification.png)

- **Composite Peak SWE (8-station triangle):** **49.1% of the 1991–2020 median** — **Rank #1 worst out of 46 years**, beating **2002 (58.6%)**, **1981 (59.5%)**, and **2012 (63.6%)**.
- **Composite April 1 SWE:** **27.0% of median** — also **Rank #1 worst of 46 years**.
- **Station-by-station breakdown (dropping *any* single station keeps the composite locked in 48.2%–49.6%):**
  - **Hoosier Pass (Breckenridge, 11,600 ft):** 45.7% peak SWE (2nd percentile), 41.9% Apr 1, 5 $\ge 4\text{"}$ snow-depth-gain days.
  - **Vail Mountain (Vail, 10,290 ft):** 45.7% peak SWE (2nd percentile), collapsed to **0.4 inches (2.1% of median)** by April 1, **0** days with $\ge 6\text{"}$ gain.
  - **Independence Pass (Sawatch/Vail–Aspen, 10,600 ft):** 47.1% peak SWE, **5.1%** Apr 1.
  - **Copper Mountain (10,500 ft):** 47.1% peak SWE, 32.1% Apr 1.
  - **Fremont Pass (11,400 ft):** 47.2% peak SWE, 46.5% Apr 1.
  - **Grizzly Peak (Loveland/A-Basin/Breck, 11,100 ft):** 51.9% peak SWE, 43.4% Apr 1.
  - **Berthoud Summit (Winter Park, 11,300 ft):** 52.6% peak SWE (4th percentile), 41.6% Apr 1.
  - **Lake Eldora (Front Range lower elevation, 9,700 ft):** 55.7% peak SWE, collapsed to **0.4 inches (3.2% of median)** by April 1.
- **Physical mechanism:** Dry ENSO-Neutral ridging (`DJF ONI = -0.39°C`) compounded by **+5.4°F DJF** (21.3°F vs. 15.9°F normal) and **+9.7°F March** (33.2°F vs. 23.5°F normal — above freezing on average at ~10,800 ft), causing **−3.06 inches of March SWE meltout**.

---

## 3. Does the 2026–27 Strong/Super El Niño Mean "Lots of Powder" for Winter Park, Vail, and Breckenridge?

**Honest verdict:** **No — not as a reliable bet.** The Winter Park–Vail–Breckenridge triangle sits **dead-center on the continental Rockies ENSO dipole hinge**, where El Niño has almost **zero linear predictive power** for total winter snowpack.

![Rockies ENSO Dipole Hinge](outputs/fig3_enso_dipole_and_powder.png)

| Rockies Band | Linear Corr ($r$ with DJF ONI) | Variance Explained ($R^2$) | La Niña Mean Peak SWE | Neutral Mean Peak SWE | Strong/Super El Niño Mean Peak SWE (95% CI) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Northern Rockies** (MT / NW WY) | **$-0.314$** ($p=0.033$) | 9.9% | **108.5%** | 107.4% | **94.0%** (`86.5–104.5%`) |
| **Central Triangle** (Winter Park–Vail–Breck) | **$-0.018$** ($p=0.905$) | **0.03%** | **103.2%** | 92.6% | **101.4%** (`93.4–112.3%`) |
| **Southern Rockies** (San Juans / Wolf Creek / N. NM) | **$+0.279$** ($p=0.060$) | 7.8% | 100.7% | 95.3% | **127.1%** (`102.8–162.1%`) |

### All 6 Strong/Super El Niños Since 1981 in the Triangle

| Water Year | Peak ONI | EP − CP (Niño 3 − 4) | Peak SWE % | Apr 1 SWE % | Mar–Apr SWE Gain | $\ge 4\text{"}$ Pow Days | DJF Avg Temp |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **WY 1983** (Super) | `+2.14°C` | `+2.11°C` (EP) | **127.2%** | 110.3% | **+6.6"** | — | — |
| **WY 1992** (Strong) | `+1.54°C` | `+0.38°C` | **92.8%** | 100.9% | +5.1" | — | 16.5°F |
| **WY 1998** (Super) | `+2.37°C` | `+2.20°C` (EP) | **97.1%** | 95.7% | +3.5" | — | 12.9°F |
| **WY 2010** (Strong) | `+1.50°C` | `-0.01°C` (CP) | **88.8%** | 88.3% | +3.0" | 13.4 | 13.6°F |
| **WY 2016** (Super) | `+2.59°C` | `+0.99°C` (EP) | **102.5%** | 107.2% | +4.3" | **16.6** | 17.3°F |
| **WY 2024** (Strong/Near-Super) | `+1.99°C` | `+0.45°C` | **99.8%** | 104.6% | +4.3" | 13.3 | 17.1°F |

### Key Nuances
- **Leave-One-Event-Out Sensitivity:** Dropping **WY 1983** (`127.2%`) drops the Strong/Super El Niño mean in the triangle from **101.4% to 96.2%** (median **97.1%**).
- **Compressed Bust Floor:** Across all 6 Strong/Super El Niños since 1981, the triangle never busted below **88.8%**.
- **Spring Surge:** March–April SWE gain averages **+4.47 inches** during Strong/Super El Niños vs. **+2.34 inches** in Neutral and **+2.93 inches** in La Niña.
- **Powder Quality (SLR) & Warming:** High-elevation median storm SLR stays ~**9.4:1** (identical to La Niña **9.5:1**), but the two most recent Strong/Super El Niños (**2016: 17.3°F**, **2024: 17.1°F**) were ~4°F warmer than 1998 (**12.9°F**), increasing wet-snow/slush risk at lower elevations (`<11,000 ft`) and in spring.
- **Where the real El Niño bullseye is:** Driving 3–4 hours south to the **San Juans** (Wolf Creek Summit / Red Mountain Pass: **127.1%** mean, up to **207.9%**).

---

## 4. How Does Going From "One of the Worst" to "One of the Best" Add Up?

![Whiplash and Transition Matrix](outputs/fig4_whiplash_and_sensitivity.png)

- **Zero Statistically Meaningful Year-to-Year Persistence:** Lag-1 peak SWE autocorrelation across 46 winters is **$r_1 = +0.119$ ($p = 0.436$, 95% CI `[-0.211, +0.425]`)**.
- **Physical reason:** Snowpack is a single-season atmospheric integrator that resets to zero every October; last winter's dry ridge does not carry over into next winter's jet stream.
- **Empirical Transition Odds After a Bottom-25% (Q1, `<87.2%`) Disaster:**
  - **27%** stayed in Q1 (`2001 → 2002`, `2021 → 2022`)
  - **18%** recovered to Q2
  - **36%** jumped to Q3 (above median — e.g. `1981 (59.5%) → 1982 (112.1%)`)
  - **17%** whiplash-jumped straight to **Q4 (top 25%)** — e.g. `2002 (58.6%) → 2003 (113.2%)` and `2018 (83.8%) → 2019 (116.3%)`.

**Bottom line:** A dramatic rebound from #1 worst (2025–26) to a solid near-normal (`~95%–105%`) or top-half winter with an active March–April spring is the most empirically grounded expectation — while a guaranteed "best-ever lots of powder" season is not supported by the I-70 data.
