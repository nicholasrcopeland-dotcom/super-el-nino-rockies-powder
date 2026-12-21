#!/usr/bin/env python3
"""Phase-3 Remote Google Colab Worker:
Empirical Validation of Global Warming & Underlying Climate Feedback Loops.

Fetches 100% public, independent agency datasets:
  1. NASA GISS GISTEMP v4 Global & Zonal Annual Temperatures (1880-2026)
  2. NOAA GML Mauna Loa CO2 Annual & Growth Rate (1959-2026)
  3. NOAA GML Global Methane CH4 Annual Mean (1984-2026)
  4. NOAA CPC Oceanic Nino Index (1950-2026) — to separate ENSO noise from forced warming
     AND empirically prove the ENSO-driven terrestrial carbon-cycle feedback (dCO2 vs ONI)!
  5. NSIDC Sea Ice Index — September Arctic Sea Ice Extent (1979-2026) for Ice-Albedo Feedback

Deterministic PRNG seed = 20261222.
"""
from __future__ import annotations

import io
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

OUT_DIR = Path(os.environ.get("OUT_DIR", "/content/elnino_phase3_out" if Path("/content").exists() else "./outputs/phase3"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261222)


def http_get_text(url: str, timeout: int = 45, retries: int = 4) -> str:
    last_exc = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Colab-Phase3-ClimateFeedbacks/1.0)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(2.0 * (attempt + 1))
    raise last_exc


def fetch_gistemp_zonal() -> pd.DataFrame:
    """Fetch NASA GISS GISTEMP v4 Zonal Annual Means (1880-present): Glob, NHem, SHem, 64N-90N, 24S-24N, etc."""
    url = "https://data.giss.nasa.gov/gistemp/tabledata_v4/ZonAnn.Ts+dSST.csv"
    txt = http_get_text(url)
    df = pd.read_csv(io.StringIO(txt), na_values=["***", "****"])
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")
    df = df.dropna(subset=["Year"]).copy()
    df["Year"] = df["Year"].astype(int)
    for c in df.columns:
        if c != "Year":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fetch_noaa_co2() -> pd.DataFrame:
    """Fetch NOAA GML Mauna Loa Annual Mean CO2 (1959-present)."""
    url = "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.csv"
    txt = http_get_text(url)
    lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("#")]
    df = pd.read_csv(io.StringIO("\n".join(lines)))
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.rename(columns={"year": "Year", "mean": "CO2_PPM"})
    df["Year"] = df["Year"].astype(int)
    df["CO2_PPM"] = pd.to_numeric(df["CO2_PPM"], errors="coerce")
    df = df.sort_values("Year").reset_index(drop=True)
    df["DCO2_PPM_YR"] = df["CO2_PPM"].diff()
    return df[["Year", "CO2_PPM", "DCO2_PPM_YR"]]


def fetch_noaa_ch4() -> pd.DataFrame:
    """Fetch NOAA GML Global Annual Mean CH4 (1984-present)."""
    url = "https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_annmean_gl.csv"
    txt = http_get_text(url)
    lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("#")]
    df = pd.read_csv(io.StringIO("\n".join(lines)))
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.rename(columns={"year": "Year", "mean": "CH4_PPB"})
    df["Year"] = df["Year"].astype(int)
    df["CH4_PPB"] = pd.to_numeric(df["CH4_PPB"], errors="coerce")
    return df[["Year", "CH4_PPB"]].sort_values("Year").reset_index(drop=True)


def fetch_noaa_oni_annual() -> pd.DataFrame:
    """Fetch NOAA CPC ONI and compute calendar-year annual mean ONI."""
    txt = http_get_text("https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt")
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1].isdigit():
            try:
                rows.append({"SEAS": parts[0], "Year": int(parts[1]), "ANOM": float(parts[3])})
            except ValueError:
                continue
    df = pd.DataFrame(rows)
    ann = df.groupby("Year")["ANOM"].mean().rename("ONI_ANN").reset_index()
    return ann


def fetch_nsidc_sep_sea_ice() -> pd.DataFrame:
    """Fetch NSIDC September Arctic Sea Ice Extent (1979-present, million km^2)."""
    urls = [
        "https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/data/N_09_extent_v3.0.csv",
        "https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/data/N_09_extent_v4.0.csv",
    ]
    for url in urls:
        try:
            txt = http_get_text(url, timeout=45, retries=2)
            df = pd.read_csv(io.StringIO(txt))
            df.columns = [c.strip().lower() for c in df.columns]
            df["Year"] = pd.to_numeric(df["year"], errors="coerce")
            df["SEP_ICE_MKM2"] = pd.to_numeric(df["extent"], errors="coerce")
            df = df[(df["SEP_ICE_MKM2"] > 0) & df["Year"].notna()][["Year", "SEP_ICE_MKM2"]].copy()
            df["Year"] = df["Year"].astype(int)
            if len(df) >= 35:
                print(f"  OK NSIDC September Arctic Sea Ice from {url}: {len(df)} yrs ({df['Year'].min()}..{df['Year'].max()})", flush=True)
                return df.sort_values("Year").reset_index(drop=True)
        except Exception as exc:
            print(f"  WARN NSIDC {url}: {exc}", flush=True)
    return pd.DataFrame(columns=["Year", "SEP_ICE_MKM2"])


def block_bootstrap_slope(x: np.ndarray, y: np.ndarray, block: int = 5, n_boot: int = 5000) -> tuple[float, float, float]:
    """Moving-block bootstrap 95% CI for OLS slope (accounts for autocorrelation in climate time series)."""
    n = len(x)
    slope0 = stats.linregress(x, y).slope
    slopes = np.empty(n_boot)
    n_blocks = int(math.ceil(n / block))
    max_start = max(1, n - block + 1)
    for b in range(n_boot):
        starts = RNG.integers(0, max_start, size=n_blocks)
        idx = np.concatenate([np.arange(s, min(s + block, n)) for s in starts])[:n]
        slopes[b] = stats.linregress(x[idx], y[idx]).slope
    lo, hi = np.percentile(slopes, [2.5, 97.5])
    return float(slope0), float(lo), float(hi)


def style_dark_ax(ax):
    ax.set_facecolor("#161b26")
    ax.tick_params(colors="#cbd5e1", labelsize=9)
    for sp in ax.spines.values():
        sp.set_color("#334155")
    ax.grid(True, color="#263044", linestyle="--", linewidth=0.6, alpha=0.7)


def main():
    t0 = time.time()
    print("[1/4] Fetching independent public climate datasets (NASA GISTEMP, NOAA CO2/CH4, ONI, NSIDC Ice)...", flush=True)
    gist = fetch_gistemp_zonal()
    co2 = fetch_noaa_co2()
    ch4 = fetch_noaa_ch4()
    oni = fetch_noaa_oni_annual()
    ice = fetch_nsidc_sep_sea_ice()

    print(f"  OK NASA GISTEMP v4 Zonal: {len(gist)} yrs ({gist['Year'].min()}..{gist['Year'].max()})", flush=True)
    print(f"  OK NOAA Mauna Loa CO2: {len(co2)} yrs ({co2['Year'].min()}..{co2['Year'].max()})", flush=True)
    print(f"  OK NOAA Global CH4: {len(ch4)} yrs ({ch4['Year'].min()}..{ch4['Year'].max()})", flush=True)

    df = gist.merge(co2, on="Year", how="left").merge(ch4, on="Year", how="left").merge(oni, on="Year", how="left").merge(ice, on="Year", how="left")

    # Rebase GISTEMP to 1880-1900 pre-industrial proxy baseline
    pre_ind = df[(df["Year"] >= 1880) & (df["Year"] <= 1900)]
    pi_glob = float(pre_ind["Glob"].mean())
    pi_arc = float(pre_ind["64N-90N"].mean())
    pi_trop = float(pre_ind["24S-24N"].mean())
    df["T_GLOB_PI"] = df["Glob"] - pi_glob
    df["T_ARC_PI"] = df["64N-90N"] - pi_arc
    df["T_TROP_PI"] = df["24S-24N"] - pi_trop

    # --- TEST 1: Empirical Warming Trend & Acceleration (ENSO-Adjusted!) ---
    print("[2/4] Testing warming trend, acceleration, and ENSO-removed forced signal...", flush=True)
    modern = df[df["Year"] >= 1970].dropna(subset=["T_GLOB_PI"]).copy()
    sl_1970, lo_1970, hi_1970 = block_bootstrap_slope(modern["Year"].values, modern["T_GLOB_PI"].values)
    early = df[(df["Year"] >= 1880) & (df["Year"] <= 1969)].dropna(subset=["T_GLOB_PI"])
    sl_early, lo_early, hi_early = block_bootstrap_slope(early["Year"].values, early["T_GLOB_PI"].values)

    # ENSO-adjusted warming (1959-present) + Radiative Forcing vs Planck-Only Baseline
    # Myhre/IPCC CO2 radiative forcing: dF_CO2 = 5.35 * ln(CO2 / 280.0)
    # Planck-only no-feedback response: dT_Planck = dF_CO2 / 3.22 (W m^-2 K^-1)
    # (Using 1959-2025 delta so we compare observed delta_T directly against CO2-only delta_F!)
    m59 = df[df["Year"] >= 1959].dropna(subset=["T_GLOB_PI", "CO2_PPM", "ONI_ANN"]).copy()
    m59["RF_CO2_WM2"] = 5.35 * np.log(m59["CO2_PPM"] / 280.0)
    m59["DT_PLANCK_ONLY_C"] = m59["RF_CO2_WM2"] / 3.22
    # Multiple regression: T_GLOB_PI ~ RF_CO2_WM2 + ONI_ANN
    X_rf = np.column_stack([np.ones(len(m59)), m59["RF_CO2_WM2"].values, m59["ONI_ANN"].values])
    beta_rf, *_ = np.linalg.lstsq(X_rf, m59["T_GLOB_PI"].values, rcond=None)
    t_pred_rf = X_rf @ beta_rf
    r2_rf_oni = 1.0 - float(np.sum((m59["T_GLOB_PI"].values - t_pred_rf) ** 2)) / float(np.sum((m59["T_GLOB_PI"].values - m59["T_GLOB_PI"].mean()) ** 2))
    # ENSO-removed temperature series
    m59["T_ENSO_REMOVED"] = m59["T_GLOB_PI"] - beta_rf[2] * m59["ONI_ANN"]
    # Implied empirical transient sensitivity (dT per W/m^2 of CO2 forcing alone, acknowledging non-CO2 GHGs & aerosols)
    emp_gain_c_per_wm2 = float(beta_rf[1])
    planck_gain_c_per_wm2 = 1.0 / 3.22
    implied_feedback_amp_ratio = emp_gain_c_per_wm2 / planck_gain_c_per_wm2

    # First-differenced check (anti-spurious-correlation check on interannual dT vs dONI!)
    m59["DT_DIFF"] = m59["T_GLOB_PI"].diff()
    m59["DONI_DIFF"] = m59["ONI_ANN"].diff()
    dsub = m59.dropna(subset=["DT_DIFF", "DONI_DIFF"])
    r_dt_doni, p_dt_doni = stats.pearsonr(dsub["DONI_DIFF"], dsub["DT_DIFF"])

    # --- TEST 2: Ice-Albedo Feedback & Arctic Amplification (1979-present) ---
    print("[3/4] Quantifying Arctic Amplification, NSIDC Sea-Ice decline, and ENSO-CO2 Carbon-Cycle Feedback...", flush=True)
    m79 = df[df["Year"] >= 1979].dropna(subset=["T_GLOB_PI", "T_ARC_PI", "T_TROP_PI"]).copy()
    sl_glob79, lo_g79, hi_g79 = block_bootstrap_slope(m79["Year"].values, m79["T_GLOB_PI"].values)
    sl_arc79, lo_a79, hi_a79 = block_bootstrap_slope(m79["Year"].values, m79["T_ARC_PI"].values)
    sl_trop79, lo_t79, hi_t79 = block_bootstrap_slope(m79["Year"].values, m79["T_TROP_PI"].values)
    arctic_amp_ratio = sl_arc79 / sl_glob79

    ice_sub = m79.dropna(subset=["SEP_ICE_MKM2"]).copy()
    if len(ice_sub) >= 30:
        sl_ice, lo_ice, hi_ice = block_bootstrap_slope(ice_sub["Year"].values, ice_sub["SEP_ICE_MKM2"].values)
        r_ice_arc, p_ice_arc = stats.pearsonr(ice_sub["T_ARC_PI"], ice_sub["SEP_ICE_MKM2"])
        # Detrended correlation (anti-spurious-trend check: do unusually warm Arctic years lose extra ice?)
        arc_detr = ice_sub["T_ARC_PI"].values - np.polyval(np.polyfit(ice_sub["Year"], ice_sub["T_ARC_PI"], 1), ice_sub["Year"])
        ice_detr = ice_sub["SEP_ICE_MKM2"].values - np.polyval(np.polyfit(ice_sub["Year"], ice_sub["SEP_ICE_MKM2"], 1), ice_sub["Year"])
        r_ice_detr, p_ice_detr = stats.pearsonr(arc_detr, ice_detr)
        ice_first5 = float(ice_sub.head(5)["SEP_ICE_MKM2"].mean())
        ice_last5 = float(ice_sub.tail(5)["SEP_ICE_MKM2"].mean())
        ice_pct_loss = 100.0 * (ice_last5 - ice_first5) / ice_first5
    else:
        sl_ice = lo_ice = hi_ice = r_ice_arc = p_ice_arc = r_ice_detr = p_ice_detr = ice_first5 = ice_last5 = ice_pct_loss = math.nan

    # --- TEST 3: Carbon-Cycle Feedback (Detrended Annual CO2 Growth Rate vs ONI!) ---
    c_sub = df[df["Year"] >= 1960].dropna(subset=["DCO2_PPM_YR", "ONI_ANN"]).copy()
    # Detrend DCO2_PPM_YR (removes smooth rise in human fossil emissions so we isolate natural sink fluctuations!)
    c_poly = np.polyfit(c_sub["Year"].values, c_sub["DCO2_PPM_YR"].values, 1)
    c_sub["DCO2_ANOM"] = c_sub["DCO2_PPM_YR"].values - np.polyval(c_poly, c_sub["Year"].values)
    r_co2_oni, p_co2_oni = stats.pearsonr(c_sub["ONI_ANN"], c_sub["DCO2_ANOM"])
    sl_co2_oni = stats.linregress(c_sub["ONI_ANN"], c_sub["DCO2_ANOM"]).slope
    el_nino_co2_anom = float(c_sub[c_sub["ONI_ANN"] >= 0.5]["DCO2_ANOM"].mean())
    la_nina_co2_anom = float(c_sub[c_sub["ONI_ANN"] <= -0.5]["DCO2_ANOM"].mean())

    # --- [4/4] Render 3 Publication Figures ---
    print("[4/4] Rendering 3 climate-feedback figures...", flush=True)
    plt.rcParams.update({
        "figure.facecolor": "#0f1117", "axes.facecolor": "#161b26",
        "text.color": "#e6e9ef", "axes.labelcolor": "#cbd5e1",
        "xtick.color": "#cbd5e1", "ytick.color": "#cbd5e1", "font.size": 10,
    })

    # FIG 8: Observed Global Warming (1880-2026) vs Planck-Only (No Feedback) Baseline
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), gridspec_kw={"width_ratios": [1.3, 1.0]})
    style_dark_ax(ax1); style_dark_ax(ax2)
    ax1.plot(df["Year"], df["T_GLOB_PI"], color="#38bdf8", lw=1.4, alpha=0.65, label="NASA GISTEMP Global Temp (vs 1880-1900)")
    ax1.plot(m59["Year"], m59["T_ENSO_REMOVED"], color="#f97316", lw=2.2, label="ENSO-Removed Forced Trend (1959-present)")
    ax1.plot(m59["Year"], m59["DT_PLANCK_ONLY_C"], color="#94a3b8", linestyle="--", lw=2.0, label="CO2 Planck-Only (No Positive Feedbacks)")
    ax1.fill_between(m59["Year"], m59["DT_PLANCK_ONLY_C"], m59["T_ENSO_REMOVED"], color="#ef4444", alpha=0.18, label="Gap Filled by Positive Feedbacks (+ Non-CO2 GHGs)")
    ax1.axhline(0, color="#64748b", lw=0.8)
    ax1.set_xlabel("Year"); ax1.set_ylabel("Temperature Anomaly vs 1880-1900 (C)")
    ax1.set_title("Validation 1: Observed Warming vs No-Feedback Planck Physics", fontsize=10.8, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8.0, facecolor="#1e2433", edgecolor="#334155")

    # Right: IPCC AR6 Assessed Feedback Budget (W m^-2 K^-1) — Visualizing Stabilizing vs Amplifying vs Uncertain!
    fb_names = [
        "Planck\n(Stabilizing)",
        "Water Vapor +\nLapse Rate",
        "Surface\nIce-Albedo",
        "Clouds\n(#1 Uncertainty)",
        "Net Feedback\n(Sum)",
    ]
    fb_vals = [-3.22, 1.30, 0.35, 0.42, -1.16]
    fb_err = [0.10, 0.14, 0.15, 0.36, 0.40]
    fb_cols = ["#38bdf8", "#ef4444", "#f97316", "#fbbf24", "#a855f7"]
    yp = np.arange(len(fb_names))
    ax2.barh(yp, fb_vals, xerr=fb_err, color=fb_cols, alpha=0.88, height=0.58, capsize=4, error_kw={"ecolor": "#e2e8f0", "lw": 1.2})
    ax2.axvline(0, color="#e2e8f0", lw=1.0)
    ax2.set_yticks(yp); ax2.set_yticklabels(fb_names, fontsize=8.8)
    ax2.set_xlabel("Feedback Parameter (W m^-2 K^-1, IPCC AR6 90% CI)")
    ax2.set_title("The Engine: Negative (Cooling) vs Positive (Amplifying) Loops", fontsize=10.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig8_warming_and_feedback_budget.png", dpi=160)
    plt.close(fig)

    # FIG 9: Arctic Amplification & NSIDC September Sea Ice (Ice-Albedo Feedback)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.1))
    style_dark_ax(ax1); style_dark_ax(ax2)
    ax1.plot(m79["Year"], m79["T_ARC_PI"], color="#ef4444", lw=2.1, label=f"Arctic 64N-90N ({sl_arc79*10:+.2f} C/dec)")
    ax1.plot(m79["Year"], m79["T_GLOB_PI"], color="#38bdf8", lw=2.0, label=f"Global Mean ({sl_glob79*10:+.2f} C/dec)")
    ax1.plot(m79["Year"], m79["T_TROP_PI"], color="#fbbf24", lw=1.6, alpha=0.85, label=f"Tropics 24S-24N ({sl_trop79*10:+.2f} C/dec)")
    ax1.set_xlabel("Year (1979-present)"); ax1.set_ylabel("Temperature Anomaly vs 1880-1900 (C)")
    ax1.set_title(f"Feedback Loop 3: Arctic Amplification = {arctic_amp_ratio:.2f}x Global Rate", fontsize=10.8, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8.3, facecolor="#1e2433", edgecolor="#334155")

    if len(ice_sub) >= 30:
        ax2.plot(ice_sub["Year"], ice_sub["SEP_ICE_MKM2"], color="#38bdf8", lw=2.1, marker="o", ms=3.2, label="NSIDC September Arctic Sea Ice Extent")
        xs_i = np.linspace(ice_sub["Year"].min(), ice_sub["Year"].max(), 50)
        ic_i = stats.linregress(ice_sub["Year"], ice_sub["SEP_ICE_MKM2"]).intercept
        ax2.plot(xs_i, ic_i + sl_ice * xs_i, color="#f97316", linestyle="--", lw=1.8,
                 label=f"Trend: {sl_ice*10:.2f}M km^2/dec ({ice_pct_loss:.0f}% loss)\nDetrended r(Arctic T, Ice) = {r_ice_detr:.2f} (p={p_ice_detr:.3f})")
        ax2.set_xlabel("Year"); ax2.set_ylabel("September Sea Ice Extent (million km^2)")
        ax2.set_title("Ice-Albedo Loop in Action: Bright Ice -> Dark Ocean", fontsize=10.8, fontweight="bold")
        ax2.legend(loc="lower left", fontsize=8.1, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig9_arctic_ice_albedo_feedback.png", dpi=160)
    plt.close(fig)

    # FIG 10: Carbon-Cycle Feedback — Detrended Annual CO2 Jump vs ENSO (Anti-Spurious-Trend Proof!)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.1), gridspec_kw={"width_ratios": [1.2, 1.0]})
    style_dark_ax(ax1); style_dark_ax(ax2)
    bar_c = ["#ef4444" if v >= 0.5 else ("#38bdf8" if v <= -0.5 else "#64748b") for v in c_sub["ONI_ANN"]]
    ax1.bar(c_sub["Year"], c_sub["DCO2_ANOM"], color=bar_c, width=0.8, alpha=0.88)
    ax1.axhline(0, color="#cbd5e1", lw=0.9)
    ax1.set_xlabel("Year (1960-present)"); ax1.set_ylabel("Detrended Annual CO2 Jump (ppm/yr)")
    ax1.set_title("Feedback Loop 4: Detrended CO2 Growth Spikes in El Nino Years", fontsize=10.5, fontweight="bold")

    ax2.scatter(c_sub["ONI_ANN"], c_sub["DCO2_ANOM"], c=bar_c, s=50, alpha=0.88, edgecolors="#0f1117", lw=0.6)
    xs_c = np.linspace(c_sub["ONI_ANN"].min(), c_sub["ONI_ANN"].max(), 50)
    ic_c = stats.linregress(c_sub["ONI_ANN"], c_sub["DCO2_ANOM"]).intercept
    ax2.plot(xs_c, ic_c + sl_co2_oni * xs_c, color="#fbbf24", linestyle="--", lw=1.8,
             label=f"r = {r_co2_oni:+.2f} (p = {p_co2_oni:.1e})\nSlope = {sl_co2_oni:+.2f} ppm/yr per +1C ONI")
    ax2.axhline(0, color="#64748b", linestyle=":", lw=0.9)
    ax2.axvline(0, color="#64748b", linestyle=":", lw=0.9)
    ax2.set_xlabel("Annual Mean ONI Anomaly (C)"); ax2.set_ylabel("Detrended CO2 Growth Anomaly (ppm/yr)")
    ax2.set_title("Warmer/Drier Tropics Absorb Less Carbon (Positive Feedback)", fontsize=10.2, fontweight="bold")
    ax2.legend(loc="upper left", fontsize=8.3, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig10_carbon_cycle_feedback.png", dpi=160)
    plt.close(fig)

    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "warming_validation": {
            "gistemp_years": [int(df["Year"].min()), int(df["Year"].max())],
            "latest_5yr_mean_vs_1880_1900_c": round(float(df.dropna(subset=["T_GLOB_PI"]).tail(5)["T_GLOB_PI"].mean()), 2),
            "trend_1880_1969_c_per_decade": round(sl_early * 10.0, 3),
            "trend_1880_1969_ci95": [round(lo_early * 10.0, 3), round(hi_early * 10.0, 3)],
            "trend_1970_present_c_per_decade": round(sl_1970 * 10.0, 3),
            "trend_1970_present_ci95": [round(lo_1970 * 10.0, 3), round(hi_1970 * 10.0, 3)],
            "acceleration_ratio_post1970_over_pre1970": round(sl_1970 / sl_early, 2),
            "co2_1959_ppm": round(float(co2.iloc[0]["CO2_PPM"]), 2),
            "co2_latest_ppm": round(float(co2.iloc[-1]["CO2_PPM"]), 2),
            "co2_latest_year": int(co2.iloc[-1]["Year"]),
            "ch4_1984_ppb": round(float(ch4.iloc[0]["CH4_PPB"]), 1),
            "ch4_latest_ppb": round(float(ch4.iloc[-1]["CH4_PPB"]), 1),
            "rf_plus_oni_r2_pct": round(r2_rf_oni * 100.0, 2),
            "first_diff_dT_vs_dONI_r": round(float(r_dt_doni), 3),
            "first_diff_dT_vs_dONI_p": round(float(p_dt_doni), 5),
            "implied_empirical_gain_over_planck_ratio": round(implied_feedback_amp_ratio, 2),
        },
        "arctic_ice_albedo_feedback": {
            "years": [int(m79["Year"].min()), int(m79["Year"].max())],
            "global_trend_1979_c_per_decade": round(sl_glob79 * 10.0, 3),
            "arctic_trend_1979_c_per_decade": round(sl_arc79 * 10.0, 3),
            "arctic_trend_ci95": [round(lo_a79 * 10.0, 3), round(hi_a79 * 10.0, 3)],
            "tropics_trend_1979_c_per_decade": round(sl_trop79 * 10.0, 3),
            "arctic_amplification_ratio": round(float(arctic_amp_ratio), 2),
            "sep_ice_trend_mkm2_per_decade": round(float(sl_ice * 10.0), 3) if math.isfinite(sl_ice) else None,
            "sep_ice_ci95": [round(float(lo_ice * 10.0), 3), round(float(hi_ice * 10.0), 3)] if math.isfinite(lo_ice) else None,
            "sep_ice_first5_mkm2": round(float(ice_first5), 2) if math.isfinite(ice_first5) else None,
            "sep_ice_last5_mkm2": round(float(ice_last5), 2) if math.isfinite(ice_last5) else None,
            "sep_ice_pct_loss": round(float(ice_pct_loss), 1) if math.isfinite(ice_pct_loss) else None,
            "detrended_r_arctic_t_vs_sep_ice": round(float(r_ice_detr), 3) if math.isfinite(r_ice_detr) else None,
            "detrended_p_arctic_t_vs_sep_ice": round(float(p_ice_detr), 5) if math.isfinite(p_ice_detr) else None,
        },
        "carbon_cycle_feedback_enso_co2": {
            "years": [int(c_sub["Year"].min()), int(c_sub["Year"].max())],
            "n_years": int(len(c_sub)),
            "detrended_r_oni_vs_dco2": round(float(r_co2_oni), 3),
            "detrended_p": round(float(p_co2_oni), 7),
            "slope_ppm_yr_per_1c_oni": round(float(sl_co2_oni), 3),
            "mean_dco2_anom_el_nino_ppm": round(el_nino_co2_anom, 3),
            "mean_dco2_anom_la_nina_ppm": round(la_nina_co2_anom, 3),
        },
    }
    (OUT_DIR / "phase3_results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"DONE Phase 3 in {results['elapsed_s']}s. Wrote phase3_results.json + 3 PNGs.", flush=True)


if __name__ == "__main__":
    main()
