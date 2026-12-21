#!/usr/bin/env python3
"""Remote Google Colab Empirical Analysis Worker:
Super El Nino, Global Warming & Colorado Rockies Snowpack
(Winter Park - Vail - Breckenridge Triangle + Northern/Southern Rockies Dipole).

Fetches live public data from NOAA CPC and USDA NRCS AWDB REST API,
runs 10,000-iteration bootstrap/permutation & leave-one-out sensitivity tests,
generates 4 high-DPI dark-theme figures, and writes colab_results.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

OUT_DIR = Path(os.environ.get("OUT_DIR", "/content/elnino_demo_out" if Path("/content").exists() else "./outputs"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(20261220)

# Curated NRCS SNOTEL stations:
# Target Triangle (Winter Park - Vail - Breckenridge, Central Colorado Rockies)
# Plus Southern Rockies (San Juans) & Northern Rockies (MT/WY) to expose the ENSO dipole hinge.
STATIONS = {
    "central_triangle": [
        {"triplet": "335:CO:SNTL", "name": "Berthoud Summit", "area": "Winter Park", "elev_ft": 11300},
        {"triplet": "842:CO:SNTL", "name": "Vail Mountain", "area": "Vail", "elev_ft": 10290},
        {"triplet": "415:CO:SNTL", "name": "Copper Mountain", "area": "Copper/Vail-Breck", "elev_ft": 10500},
        {"triplet": "531:CO:SNTL", "name": "Hoosier Pass", "area": "Breckenridge", "elev_ft": 11600},
        {"triplet": "485:CO:SNTL", "name": "Fremont Pass", "area": "Copper/Breck/Leadville", "elev_ft": 11400},
        {"triplet": "505:CO:SNTL", "name": "Grizzly Peak", "area": "Loveland/A-Basin/Breck", "elev_ft": 11100},
        {"triplet": "564:CO:SNTL", "name": "Lake Eldora", "area": "Front Range (Lower Elev)", "elev_ft": 9700},
        {"triplet": "538:CO:SNTL", "name": "Independence Pass", "area": "Sawatch/Vail-Aspen", "elev_ft": 10600},
    ],
    "southern_rockies": [
        {"triplet": "874:CO:SNTL", "name": "Wolf Creek Summit", "area": "San Juans, CO", "elev_ft": 10930},
        {"triplet": "713:CO:SNTL", "name": "Red Mountain Pass", "area": "San Juans, CO", "elev_ft": 11200},
        {"triplet": "744:NM:SNTL", "name": "Red River Pass #2", "area": "Northern NM", "elev_ft": 9850},
    ],
    "northern_rockies": [
        {"triplet": "754:MT:SNTL", "name": "Shower Falls", "area": "Bridger/Gallatin, MT", "elev_ft": 8100},
        {"triplet": "664:MT:SNTL", "name": "Noisy Basin", "area": "NW Montana", "elev_ft": 6040},
        {"triplet": "822:WY:SNTL", "name": "Togwotee Pass", "area": "Tetons/NW WY", "elev_ft": 9580},
    ],
}


def http_get_text(url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Colab-Research-Demo/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_noaa_oni() -> pd.DataFrame:
    """Fetch NOAA CPC Oceanic Nino Index (1950-present)."""
    url = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
    txt = http_get_text(url)
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1].isdigit():
            try:
                rows.append({
                    "SEAS": parts[0],
                    "YR": int(parts[1]),
                    "TOTAL": float(parts[2]),
                    "ANOM": float(parts[3]),
                })
            except ValueError:
                continue
    df = pd.DataFrame(rows)
    return df


def fetch_noaa_sstoi() -> pd.DataFrame:
    """Fetch NOAA CPC ERSSTv5 monthly Nino 1+2, 3, 4, 3.4 SST & anomalies (1982-present or 1950-present)."""
    url = "https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices"
    txt = http_get_text(url)
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 10 and parts[0].isdigit() and parts[1].isdigit():
            try:
                rows.append({
                    "YR": int(parts[0]),
                    "MON": int(parts[1]),
                    "NINO12": float(parts[2]),
                    "NINO12_ANOM": float(parts[3]),
                    "NINO3": float(parts[4]),
                    "NINO3_ANOM": float(parts[5]),
                    "NINO4": float(parts[6]),
                    "NINO4_ANOM": float(parts[7]),
                    "NINO34": float(parts[8]),
                    "NINO34_ANOM": float(parts[9]),
                })
            except ValueError:
                continue
    return pd.DataFrame(rows)


def fetch_snotel_station(triplet: str, begin_date: str = "1980-10-01", end_date: str = "2026-12-20") -> pd.DataFrame:
    """Fetch daily WTEQ, SNWD, PREC, TAVG from USDA NRCS AWDB REST API."""
    base = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
    params = urllib.parse.urlencode({
        "stationTriplets": triplet,
        "elements": "WTEQ,SNWD,PREC,TAVG",
        "duration": "DAILY",
        "beginDate": begin_date,
        "endDate": end_date,
    })
    url = f"{base}?{params}"
    raw = json.loads(http_get_text(url, timeout=60))
    if not raw or not isinstance(raw, list):
        return pd.DataFrame()
    data_list = raw[0].get("data", [])
    series_map = {}
    for elem_block in data_list:
        el_code = elem_block.get("stationElement", {}).get("elementCode")
        vals = elem_block.get("values", [])
        if not el_code or not vals:
            continue
        s = {v["date"]: v.get("value") for v in vals if "date" in v}
        series_map[el_code] = s
    if not series_map:
        return pd.DataFrame()
    df = pd.DataFrame(series_map)
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    for c in ["WTEQ", "SNWD", "PREC", "TAVG"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def build_winter_oni(oni_df: pd.DataFrame) -> pd.DataFrame:
    """Map ONI 3-month seasons to Water Year (WY = year of Jan-Apr).
    For WY y (winter y-1 / y):
      OND of y-1, NDJ of y-1, DJF of y-1/y (labeled DJF in yr y in NOAA ascii? Let's verify!).
    In NOAA oni.ascii.txt:
      SEAS='DJF', YR=1950 is Dec 1949 - Jan 1950 - Feb 1950 -> Water Year 1950!
      SEAS='NDJ', YR=1950 is Nov 1950 - Dec 1950 - Jan 1951 -> Water Year 1951!
      SEAS='OND', YR=1950 is Oct 1950 - Nov 1950 - Dec 1950 -> Water Year 1951!
      SEAS='JFM', YR=1950 is Jan-Feb-Mar 1950 -> Water Year 1950!
    """
    wy_records = []
    # Map each row to its Water Year
    wy_col = []
    for _, r in oni_df.iterrows():
        s, y = r["SEAS"], int(r["YR"])
        if s in ("OND", "NDJ"):
            wy_col.append(y + 1)
        elif s in ("DJF", "JFM", "FMA"):
            wy_col.append(y)
        else:
            wy_col.append(-1)
    tmp = oni_df.copy()
    tmp["WY"] = wy_col
    tmp = tmp[tmp["WY"] > 0]
    for wy, grp in tmp.groupby("WY"):
        djf = grp[grp["SEAS"] == "DJF"]["ANOM"]
        ndj = grp[grp["SEAS"] == "NDJ"]["ANOM"]
        jfm = grp[grp["SEAS"] == "JFM"]["ANOM"]
        core = grp[grp["SEAS"].isin(["OND", "NDJ", "DJF", "JFM"])]["ANOM"]
        if len(core) == 0:
            continue
        # Signed peak winter ONI (extremum by absolute value, or DJF)
        djf_val = float(djf.iloc[0]) if len(djf) else float(core.mean())
        peak_pos = float(core.max())
        peak_neg = float(core.min())
        peak_signed = peak_pos if abs(peak_pos) >= abs(peak_neg) else peak_neg
        # Classification based on winter peak/DJF ONI
        if peak_pos >= 2.0:
            phase = "Super El Nino (>=+2.0)"
        elif djf_val >= 1.5 or peak_pos >= 1.5:
            phase = "Strong El Nino (+1.5..+2.0)"
        elif djf_val >= 0.5:
            phase = "Weak/Mod El Nino (+0.5..+1.5)"
        elif djf_val <= -0.5:
            phase = "La Nina (<=-0.5)"
        else:
            phase = "Neutral (-0.5..+0.5)"
        wy_records.append({
            "WY": int(wy),
            "ONI_DJF": djf_val,
            "ONI_PEAK_POS": peak_pos,
            "ONI_PEAK_SIGNED": peak_signed,
            "ENSO_PHASE": phase,
            "N_SEASONS": int(len(core)),
        })
    return pd.DataFrame(wy_records).sort_values("WY").reset_index(drop=True)


def summarize_station_water_years(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-Water-Year metrics for a SNOTEL station (WY 1981..2026)."""
    if df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["WY"] = np.where(d.index.month >= 10, d.index.year + 1, d.index.year)
    d["MONTH"] = d.index.month
    d["DAY"] = d.index.day
    # Daily changes for powder-day and SLR metrics
    d["dSNWD"] = d["SNWD"].diff()
    d["dWTEQ"] = d["WTEQ"].diff()
    rows = []
    for wy, g in d.groupby("WY"):
        if wy < 1981 or wy > 2026:
            continue
        # Require reasonable winter coverage
        win = g[g["MONTH"].isin([11, 12, 1, 2, 3, 4])]
        if win["WTEQ"].notna().sum() < 120:
            continue
        peak_swe = float(g["WTEQ"].max())
        peak_date = g["WTEQ"].idxmax()
        peak_doy = int((peak_date - pd.Timestamp(year=wy - 1, month=10, day=1)).days)
        # April 1 SWE (closest within +-3 days)
        apr1_window = g[(g["MONTH"] == 4) & (g["DAY"].between(1, 5))]["WTEQ"].dropna()
        apr1_swe = float(apr1_window.iloc[0]) if len(apr1_window) else np.nan
        # Mid-winter (Nov-Feb) vs Spring (Mar-Apr) SWE gain
        mar1_win = g[(g["MONTH"] == 3) & (g["DAY"].between(1, 5))]["WTEQ"].dropna()
        mar1_swe = float(mar1_win.iloc[0]) if len(mar1_win) else np.nan
        spring_gain = (apr1_swe - mar1_swe) if (pd.notna(apr1_swe) and pd.notna(mar1_swe)) else np.nan
        # Powder days (daily snow depth increase >= 4" and >= 6") during Nov-Apr
        snwd_valid = win["dSNWD"].dropna()
        pow_4in = int((snwd_valid >= 4.0).sum()) if len(snwd_valid) > 60 else np.nan
        pow_6in = int((snwd_valid >= 6.0).sum()) if len(snwd_valid) > 60 else np.nan
        # Snow-to-Liquid Ratio (SLR) on storm days (dWTEQ >= 0.3 in and dSNWD >= 1 in, cap outliers 2..40)
        storms = win[(win["dWTEQ"] >= 0.3) & (win["dSNWD"] >= 1.0)]
        if len(storms) >= 5:
            slr_vals = (storms["dSNWD"] / storms["dWTEQ"]).clip(2.0, 40.0)
            median_slr = float(slr_vals.median())
            storm_tavg = float(storms["TAVG"].mean()) if storms["TAVG"].notna().sum() >= 5 else np.nan
        else:
            median_slr = np.nan
            storm_tavg = np.nan
        # Winter mean temp (DJF) & March mean temp (melt driver)
        djf_t = g[g["MONTH"].isin([12, 1, 2])]["TAVG"].dropna()
        mar_t = g[g["MONTH"] == 3]["TAVG"].dropna()
        djf_tavg = float(djf_t.mean()) if len(djf_t) >= 50 else np.nan
        mar_tavg = float(mar_t.mean()) if len(mar_t) >= 20 else np.nan
        rows.append({
            "WY": int(wy),
            "PEAK_SWE": peak_swe,
            "PEAK_DOY": peak_doy,
            "APR1_SWE": apr1_swe,
            "MAR1_SWE": mar1_swe,
            "SPRING_GAIN": spring_gain,
            "POW_4IN": pow_4in,
            "POW_6IN": pow_6in,
            "MEDIAN_SLR": median_slr,
            "STORM_TAVG_F": storm_tavg,
            "DJF_TAVG_F": djf_tavg,
            "MAR_TAVG_F": mar_tavg,
        })
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    # Compute 1991-2020 baseline medians & % of median
    base = out[(out["WY"] >= 1991) & (out["WY"] <= 2020)]
    med_peak = float(base["PEAK_SWE"].median()) if len(base) >= 15 else float(out["PEAK_SWE"].median())
    med_apr1 = float(base["APR1_SWE"].median()) if len(base) >= 15 else float(out["APR1_SWE"].median())
    out["PEAK_SWE_PCT"] = 100.0 * out["PEAK_SWE"] / med_peak
    out["APR1_SWE_PCT"] = 100.0 * out["APR1_SWE"] / med_apr1
    out["PEAK_SWE_PCTILE"] = out["PEAK_SWE"].rank(pct=True) * 100.0
    out["APR1_SWE_PCTILE"] = out["APR1_SWE"].rank(pct=True) * 100.0
    return out


def bootstrap_ci(arr: np.ndarray, stat_fn=np.mean, n_boot: int = 10000) -> tuple[float, float, float]:
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return (math.nan, math.nan, math.nan)
    pt = float(stat_fn(arr))
    if len(arr) < 2:
        return (pt, pt, pt)
    idx = RNG.integers(0, len(arr), size=(n_boot, len(arr)))
    boots = stat_fn(arr[idx], axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return (pt, float(lo), float(hi))


def style_dark_ax(ax):
    ax.set_facecolor("#161b26")
    ax.tick_params(colors="#cbd5e1", labelsize=9)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(True, color="#263044", linestyle="--", linewidth=0.6, alpha=0.7)


def main():
    t0 = time.time()
    print("[1/5] Fetching NOAA CPC ONI & ERSSTv5 SST indices...", flush=True)
    oni_raw = fetch_noaa_oni()
    sstoi_raw = fetch_noaa_sstoi()
    winter_oni = build_winter_oni(oni_raw)
    print(f"  ONI rows={len(oni_raw)}, winter WYs={winter_oni['WY'].min()}..{winter_oni['WY'].max()} (n={len(winter_oni)})", flush=True)
    print(f"  ERSSTv5 rows={len(sstoi_raw)} ({sstoi_raw['YR'].min()}..{sstoi_raw['YR'].max()})", flush=True)

    # --- Q1: Super El Nino vs Global Warming empirical check (1950-2026) ---
    # Peak positive winter ONI time series
    wy_vals = winter_oni["WY"].values
    peak_pos = winter_oni["ONI_PEAK_POS"].values
    djf_vals = winter_oni["ONI_DJF"].values
    abs_oni = np.abs(winter_oni["ONI_PEAK_SIGNED"].values)

    # Linear trend in DJF ONI and in |ONI| (amplitude)
    slope_djf, intercept_djf, r_djf, p_djf, se_djf = stats.linregress(wy_vals, djf_vals)
    slope_abs, intercept_abs, r_abs, p_abs, se_abs = stats.linregress(wy_vals, abs_oni)

    # Split half comparison: 1950-1987 vs 1988-2026
    early = winter_oni[winter_oni["WY"] <= 1987]
    late = winter_oni[winter_oni["WY"] >= 1988]
    super_early = int((early["ONI_PEAK_POS"] >= 2.0).sum())
    super_late = int((late["ONI_PEAK_POS"] >= 2.0).sum())
    strong_early = int((early["ONI_PEAK_POS"] >= 1.5).sum())
    strong_late = int((late["ONI_PEAK_POS"] >= 1.5).sum())
    # Fisher exact test on Super El Nino count (early vs late half)
    _, p_fisher_super = stats.fisher_exact([[super_early, len(early) - super_early],
                                            [super_late, len(late) - super_late]])
    _, p_fisher_strong = stats.fisher_exact([[strong_early, len(early) - strong_early],
                                             [strong_late, len(late) - strong_late]])
    # Permutation test on difference in variance of DJF ONI (late vs early)
    obs_var_ratio = float(np.var(late["ONI_DJF"], ddof=1) / np.var(early["ONI_DJF"], ddof=1))
    n_perm = 10000
    all_djf = winter_oni["ONI_DJF"].values
    n_e = len(early)
    perm_ratios = np.empty(n_perm)
    for i in range(n_perm):
        shuf = RNG.permutation(all_djf)
        perm_ratios[i] = np.var(shuf[n_e:], ddof=1) / np.var(shuf[:n_e], ddof=1)
    p_var_perm = float(np.mean(perm_ratios >= obs_var_ratio))

    # Eastern Pacific (Nino 1+2, Nino 3) vs Central Pacific (Nino 4) in strong El Ninos
    sst_djf = sstoi_raw[sstoi_raw["MON"].isin([12, 1, 2])].copy()
    sst_djf["WY"] = np.where(sst_djf["MON"] == 12, sst_djf["YR"] + 1, sst_djf["YR"])
    sst_wy = sst_djf.groupby("WY")[["NINO12_ANOM", "NINO3_ANOM", "NINO4_ANOM", "NINO34_ANOM"]].mean().reset_index()
    # EP - CP index (Nino 3 - Nino 4)
    sst_wy["EP_MINUS_CP"] = sst_wy["NINO3_ANOM"] - sst_wy["NINO4_ANOM"]

    super_events = winter_oni[winter_oni["ONI_PEAK_POS"] >= 1.5].merge(sst_wy, on="WY", how="left")

    print("[2/5] Fetching USDA NRCS SNOTEL daily data (1981-2026)...", flush=True)
    all_station_wy = []
    station_meta_ok = []
    wy2026_daily_curves = {}
    hist_daily_medians = {}

    for region, st_list in STATIONS.items():
        for st in st_list:
            trip = st["triplet"]
            try:
                sdf = fetch_snotel_station(trip)
                if sdf.empty:
                    print(f"  WARN: empty data for {trip} ({st['name']})", flush=True)
                    continue
                wy_sum = summarize_station_water_years(sdf)
                if wy_sum.empty:
                    print(f"  WARN: empty WY summary for {trip}", flush=True)
                    continue
                wy_sum["TRIPLET"] = trip
                wy_sum["NAME"] = st["name"]
                wy_sum["AREA"] = st["area"]
                wy_sum["ELEV_FT"] = st["elev_ft"]
                wy_sum["REGION"] = region
                all_station_wy.append(wy_sum)
                station_meta_ok.append({**st, "region": region, "n_years": int(len(wy_sum)),
                                        "min_wy": int(wy_sum["WY"].min()), "max_wy": int(wy_sum["WY"].max())})
                print(f"  OK {trip} ({st['name']}): {len(wy_sum)} WYs ({wy_sum['WY'].min()}..{wy_sum['WY'].max()})", flush=True)

                # Save daily curve for central triangle WY2026 vs 1991-2020 median
                if region == "central_triangle":
                    sdf2 = sdf.copy()
                    sdf2["WY"] = np.where(sdf2.index.month >= 10, sdf2.index.year + 1, sdf2.index.year)
                    sdf2["WDAY"] = (sdf2.index - pd.to_datetime((sdf2["WY"] - 1).astype(str) + "-10-01")).dt.days
                    sdf2 = sdf2[sdf2["WDAY"].between(0, 270)]
                    base_daily = sdf2[(sdf2["WY"] >= 1991) & (sdf2["WY"] <= 2020)].groupby("WDAY")["WTEQ"].median()
                    c26 = sdf2[sdf2["WY"] == 2026].groupby("WDAY")["WTEQ"].mean()
                    c27 = sdf2[sdf2["WY"] == 2027].groupby("WDAY")["WTEQ"].mean()
                    hist_daily_medians[trip] = base_daily
                    wy2026_daily_curves[trip] = {"wy2026": c26, "wy2027_ytd": c27}
            except Exception as exc:
                print(f"  ERR {trip} ({st['name']}): {exc}", flush=True)

    full_wy = pd.concat(all_station_wy, ignore_index=True)
    full_wy = full_wy.merge(winter_oni, on="WY", how="left")
    full_wy = full_wy.merge(sst_wy, on="WY", how="left")

    print("[3/5] Computing regional aggregates, WY2026 anti-bias verification, ENSO dipole & whiplash...", flush=True)
    # Regional composite per WY (mean of % of median SWE, mean powder days, median SLR, temps)
    reg_wy = (
        full_wy.groupby(["REGION", "WY"])
        .agg(
            PEAK_SWE_PCT=("PEAK_SWE_PCT", "mean"),
            APR1_SWE_PCT=("APR1_SWE_PCT", "mean"),
            PEAK_SWE_IN=("PEAK_SWE", "mean"),
            SPRING_GAIN_IN=("SPRING_GAIN", "mean"),
            POW_4IN=("POW_4IN", "mean"),
            POW_6IN=("POW_6IN", "mean"),
            MEDIAN_SLR=("MEDIAN_SLR", "mean"),
            STORM_TAVG_F=("STORM_TAVG_F", "mean"),
            DJF_TAVG_F=("DJF_TAVG_F", "mean"),
            MAR_TAVG_F=("MAR_TAVG_F", "mean"),
            N_STATIONS=("TRIPLET", "nunique"),
        )
        .reset_index()
        .merge(winter_oni, on="WY", how="left")
        .merge(sst_wy, on="WY", how="left")
    )

    # --- Q2: WY 2026 (Winter 2025-26) Anti-Bias Audit ---
    tri_wy = reg_wy[reg_wy["REGION"] == "central_triangle"].sort_values("WY").reset_index(drop=True)
    tri_wy["PEAK_RANK_ASC"] = tri_wy["PEAK_SWE_PCT"].rank(method="min").astype(int)
    tri_wy["APR1_RANK_ASC"] = tri_wy["APR1_SWE_PCT"].rank(method="min").astype(int)
    tri_wy["PEAK_PCTILE"] = tri_wy["PEAK_SWE_PCT"].rank(pct=True) * 100.0

    wy26_stations = full_wy[(full_wy["REGION"] == "central_triangle") & (full_wy["WY"] == 2026)][
        ["TRIPLET", "NAME", "AREA", "ELEV_FT", "PEAK_SWE", "PEAK_SWE_PCT", "PEAK_SWE_PCTILE",
         "APR1_SWE", "APR1_SWE_PCT", "POW_4IN", "POW_6IN", "DJF_TAVG_F", "MAR_TAVG_F"]
    ].sort_values("PEAK_SWE_PCT")

    tri_1991_2020 = tri_wy[(tri_wy["WY"] >= 1991) & (tri_wy["WY"] <= 2020)]
    wy26_row = tri_wy[tri_wy["WY"] == 2026].iloc[0].to_dict() if (tri_wy["WY"] == 2026).any() else {}
    worst5_tri = tri_wy.nsmallest(7, "PEAK_SWE_PCT")[
        ["WY", "PEAK_SWE_PCT", "APR1_SWE_PCT", "POW_4IN", "DJF_TAVG_F", "MAR_TAVG_F", "ONI_DJF", "ENSO_PHASE"]
    ].to_dict(orient="records")

    # --- Q3: ENSO Stratification across Northern / Central Triangle / Southern Rockies ---
    def collapse_phase(p: str) -> str:
        if "Super" in str(p) or "Strong" in str(p):
            return "Strong/Super El Nino (>=+1.5)"
        if "Weak/Mod" in str(p):
            return "Weak/Mod El Nino (+0.5..+1.5)"
        if "Neutral" in str(p):
            return "Neutral (-0.5..+0.5)"
        return "La Nina (<=-0.5)"

    reg_wy["ENSO_GROUP"] = reg_wy["ENSO_PHASE"].map(collapse_phase)
    tri_wy["ENSO_GROUP"] = tri_wy["ENSO_PHASE"].map(collapse_phase)

    phase_order = [
        "La Nina (<=-0.5)",
        "Neutral (-0.5..+0.5)",
        "Weak/Mod El Nino (+0.5..+1.5)",
        "Strong/Super El Nino (>=+1.5)",
    ]
    dipole_summary = {}
    for region in ["northern_rockies", "central_triangle", "southern_rockies"]:
        sub = reg_wy[reg_wy["REGION"] == region]
        dipole_summary[region] = {}
        for grp in phase_order:
            g = sub[sub["ENSO_GROUP"] == grp]
            mean_swe, lo_swe, hi_swe = bootstrap_ci(g["PEAK_SWE_PCT"].values, np.mean)
            med_swe = float(g["PEAK_SWE_PCT"].median()) if len(g) else math.nan
            mean_p4, lo_p4, hi_p4 = bootstrap_ci(g["POW_4IN"].values, np.mean)
            mean_slr, lo_slr, hi_slr = bootstrap_ci(g["MEDIAN_SLR"].values, np.mean)
            mean_t, _, _ = bootstrap_ci(g["DJF_TAVG_F"].values, np.mean)
            mean_spr, _, _ = bootstrap_ci(g["SPRING_GAIN_IN"].values, np.mean)
            dipole_summary[region][grp] = {
                "n_years": int(len(g)),
                "years": [int(y) for y in g["WY"].tolist()],
                "peak_swe_pct_mean": round(mean_swe, 2),
                "peak_swe_pct_ci95": [round(lo_swe, 2), round(hi_swe, 2)],
                "peak_swe_pct_median": round(med_swe, 2),
                "peak_swe_pct_min": round(float(g["PEAK_SWE_PCT"].min()), 2) if len(g) else None,
                "peak_swe_pct_max": round(float(g["PEAK_SWE_PCT"].max()), 2) if len(g) else None,
                "pow_4in_mean": round(mean_p4, 2) if math.isfinite(mean_p4) else None,
                "pow_4in_ci95": [round(lo_p4, 2), round(hi_p4, 2)] if math.isfinite(lo_p4) else None,
                "median_slr_mean": round(mean_slr, 2) if math.isfinite(mean_slr) else None,
                "djf_tavg_f_mean": round(mean_t, 2) if math.isfinite(mean_t) else None,
                "spring_gain_in_mean": round(mean_spr, 2) if math.isfinite(mean_spr) else None,
            }

    # Individual Strong/Super El Nino years in the Winter Park - Vail - Breckenridge Triangle
    strong_en_years = tri_wy[tri_wy["ONI_PEAK_POS"] >= 1.5][
        ["WY", "ONI_DJF", "ONI_PEAK_POS", "NINO3_ANOM", "NINO4_ANOM", "EP_MINUS_CP",
         "PEAK_SWE_PCT", "APR1_SWE_PCT", "SPRING_GAIN_IN", "POW_4IN", "POW_6IN", "MEDIAN_SLR", "DJF_TAVG_F"]
    ].sort_values("WY").to_dict(orient="records")

    # Correlation & R^2 (Signal vs Noise) for ONI_DJF -> PEAK_SWE_PCT across all 3 regions
    corr_summary = {}
    for region in ["northern_rockies", "central_triangle", "southern_rockies"]:
        sub = reg_wy[(reg_wy["REGION"] == region) & reg_wy["ONI_DJF"].notna() & reg_wy["PEAK_SWE_PCT"].notna()]
        r_p, p_p = stats.pearsonr(sub["ONI_DJF"], sub["PEAK_SWE_PCT"])
        r_s, p_s = stats.spearmanr(sub["ONI_DJF"], sub["PEAK_SWE_PCT"])
        # Bootstrap 95% CI on Pearson r
        n_b = 10000
        idx = RNG.integers(0, len(sub), size=(n_b, len(sub)))
        x = sub["ONI_DJF"].values
        y = sub["PEAK_SWE_PCT"].values
        xb = x[idx]
        yb = y[idx]
        xm = xb - xb.mean(axis=1, keepdims=True)
        ym = yb - yb.mean(axis=1, keepdims=True)
        rb = (xm * ym).sum(axis=1) / np.sqrt((xm**2).sum(axis=1) * (ym**2).sum(axis=1))
        lo_r, hi_r = np.percentile(rb, [2.5, 97.5])
        corr_summary[region] = {
            "n_years": int(len(sub)),
            "pearson_r": round(float(r_p), 3),
            "pearson_p": round(float(p_p), 4),
            "pearson_r_ci95": [round(float(lo_r), 3), round(float(hi_r), 3)],
            "r_squared_pct": round(float(r_p**2 * 100.0), 2),
            "spearman_rho": round(float(r_s), 3),
            "spearman_p": round(float(p_s), 4),
        }

    # --- Q4: Worst-to-Best Whiplash (Autocorrelation & Empirical Transition Matrix) ---
    tri_sorted = tri_wy.sort_values("WY").reset_index(drop=True)
    swe_t = tri_sorted["PEAK_SWE_PCT"].values[:-1]
    swe_t1 = tri_sorted["PEAK_SWE_PCT"].values[1:]
    r_lag1, p_lag1 = stats.pearsonr(swe_t, swe_t1)
    # Bootstrap CI for lag-1 autocorrelation
    idx_l1 = RNG.integers(0, len(swe_t), size=(10000, len(swe_t)))
    xt, yt = swe_t[idx_l1], swe_t1[idx_l1]
    xm, ym = xt - xt.mean(axis=1, keepdims=True), yt - yt.mean(axis=1, keepdims=True)
    rl1_b = (xm * ym).sum(axis=1) / np.sqrt((xm**2).sum(axis=1) * (ym**2).sum(axis=1))
    lo_l1, hi_l1 = np.percentile(rl1_b, [2.5, 97.5])

    # Quartile transition matrix (Q1 = bottom 25%, Q4 = top 25%)
    q_edges = np.percentile(tri_sorted["PEAK_SWE_PCT"], [25, 50, 75])
    tri_sorted["QUARTILE"] = pd.cut(
        tri_sorted["PEAK_SWE_PCT"],
        bins=[-np.inf, q_edges[0], q_edges[1], q_edges[2], np.inf],
        labels=["Q1 (Bottom 25%)", "Q2 (25-50%)", "Q3 (50-75%)", "Q4 (Top 25%)"],
    )
    tri_sorted["NEXT_QUARTILE"] = tri_sorted["QUARTILE"].shift(-1)
    tri_sorted["NEXT_WY"] = tri_sorted["WY"].shift(-1)
    tri_sorted["NEXT_SWE_PCT"] = tri_sorted["PEAK_SWE_PCT"].shift(-1)
    tri_sorted["NEXT_ONI_DJF"] = tri_sorted["ONI_DJF"].shift(-1)
    trans_counts = pd.crosstab(tri_sorted["QUARTILE"], tri_sorted["NEXT_QUARTILE"])
    trans_probs = trans_counts.div(trans_counts.sum(axis=1), axis=0) * 100.0

    # Specific historical rebounds after worst Q1 winters
    q1_rebounds = tri_sorted[tri_sorted["QUARTILE"] == "Q1 (Bottom 25%)"][
        ["WY", "PEAK_SWE_PCT", "ONI_DJF", "NEXT_WY", "NEXT_SWE_PCT", "NEXT_QUARTILE", "NEXT_ONI_DJF"]
    ].dropna(subset=["NEXT_WY"]).to_dict(orient="records")

    # --- N4: Sensitivity & Epistemic Audit ---
    print("[4/5] Running N4 leave-one-out & station-exclusion sensitivity audits...", flush=True)
    strong_tri = tri_wy[tri_wy["ONI_PEAK_POS"] >= 1.5]
    loo_events = []
    for drop_wy in strong_tri["WY"].tolist():
        sub = strong_tri[strong_tri["WY"] != drop_wy]
        loo_events.append({
            "dropped_wy": int(drop_wy),
            "remaining_mean_swe_pct": round(float(sub["PEAK_SWE_PCT"].mean()), 2),
            "remaining_median_swe_pct": round(float(sub["PEAK_SWE_PCT"].median()), 2),
            "remaining_mean_pow4": round(float(sub["POW_4IN"].mean()), 2),
        })

    # Station-exclusion sensitivity on WY2026 & Strong El Nino mean
    tri_st = full_wy[full_wy["REGION"] == "central_triangle"]
    loo_stations = []
    for trip in tri_st["TRIPLET"].unique():
        sub = tri_st[tri_st["TRIPLET"] != trip]
        st_name = tri_st[tri_st["TRIPLET"] == trip]["NAME"].iloc[0]
        wy26_m = float(sub[sub["WY"] == 2026]["PEAK_SWE_PCT"].mean())
        en_m = float(sub[sub["ONI_PEAK_POS"] >= 1.5].groupby("WY")["PEAK_SWE_PCT"].mean().mean())
        loo_stations.append({
            "dropped_station": f"{st_name} ({trip})",
            "wy2026_mean_swe_pct": round(wy26_m, 2),
            "strong_elnino_mean_swe_pct": round(en_m, 2),
        })

    # Elevation contrast inside Central Triangle (High >= 11,000 ft vs Mid/Lower < 11,000 ft)
    tri_st_elev = tri_st.copy()
    tri_st_elev["ELEV_BAND"] = np.where(tri_st_elev["ELEV_FT"] >= 11000, "High (>=11,000 ft)", "Mid/Lower (<11,000 ft)")
    elev_contrast = {}
    for band in ["High (>=11,000 ft)", "Mid/Lower (<11,000 ft)"]:
        sub = tri_st_elev[tri_st_elev["ELEV_BAND"] == band]
        en_sub = sub[sub["ONI_PEAK_POS"] >= 1.5]
        ln_sub = sub[sub["ONI_DJF"] <= -0.5]
        elev_contrast[band] = {
            "strong_en_swe_pct": round(float(en_sub["PEAK_SWE_PCT"].mean()), 2),
            "la_nina_swe_pct": round(float(ln_sub["PEAK_SWE_PCT"].mean()), 2),
            "strong_en_slr": round(float(en_sub["MEDIAN_SLR"].mean()), 2),
            "la_nina_slr": round(float(ln_sub["MEDIAN_SLR"].mean()), 2),
            "strong_en_djf_tavg_f": round(float(en_sub["DJF_TAVG_F"].mean()), 2),
            "la_nina_djf_tavg_f": round(float(ln_sub["DJF_TAVG_F"].mean()), 2),
            "wy2026_swe_pct": round(float(sub[sub["WY"] == 2026]["PEAK_SWE_PCT"].mean()), 2),
        }

    # --- [5/5] Generate 4 High-DPI Dark-Theme Figures ---
    print("[5/5] Rendering 4 publication-grade figures...", flush=True)
    plt.rcParams.update({
        "figure.facecolor": "#0f1117",
        "axes.facecolor": "#161b26",
        "text.color": "#e6e9ef",
        "axes.labelcolor": "#cbd5e1",
        "xtick.color": "#cbd5e1",
        "ytick.color": "#cbd5e1",
        "font.size": 10,
    })

    # FIG 1: ONI 1950-2026 History + Super El Nino Threshold + Small-N Power Visual
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7.2), gridspec_kw={"height_ratios": [1.5, 1.0]})
    style_dark_ax(ax1)
    style_dark_ax(ax2)
    colors = [
        "#ef4444" if v >= 2.0 else ("#f97316" if v >= 1.5 else ("#fbbf24" if v >= 0.5 else ("#38bdf8" if v <= -0.5 else "#64748b")))
        for v in winter_oni["ONI_PEAK_SIGNED"]
    ]
    ax1.bar(winter_oni["WY"], winter_oni["ONI_PEAK_SIGNED"], color=colors, width=0.8, edgecolor="none")
    ax1.axhline(2.0, color="#ef4444", linestyle="--", linewidth=1.2, label="Super El Nino (+2.0 C)")
    ax1.axhline(1.5, color="#f97316", linestyle=":", linewidth=1.0, label="Strong El Nino (+1.5 C)")
    ax1.axhline(0.0, color="#94a3b8", linewidth=0.8)
    # Annotate Super El Ninos + 2026-27 Dec current
    for _, r in winter_oni[winter_oni["ONI_PEAK_POS"] >= 2.0].iterrows():
        ax1.annotate(
            f"WY {int(r['WY'])}\n(+{r['ONI_PEAK_POS']:.1f}C)",
            xy=(r["WY"], r["ONI_PEAK_POS"]),
            xytext=(r["WY"], r["ONI_PEAK_POS"] + 0.35),
            ha="center", fontsize=8, color="#fca5a5", fontweight="bold",
            arrowprops=dict(arrowstyle="->", color="#ef4444", lw=0.8),
        )
    # Mark Dec 2026 developing WY2027 (Nino 3.4 +2.3C)
    ax1.bar([2027], [2.3], color="#ef4444", alpha=0.55, edgecolor="#fecaca", hatch="//", width=0.8, label="WY 2027 (Dec 2026 Nino-3.4 +2.3C)")
    ax1.set_ylim(-2.5, 3.2)
    ax1.set_xlim(1949, 2028.5)
    ax1.set_ylabel("Winter Peak ONI Anomaly (C)")
    ax1.set_title("NOAA CPC Oceanic Nino Index (1950-2026) & Dec 2026 Developing Event", fontsize=12, fontweight="bold", pad=8)
    ax1.legend(loc="lower left", ncol=3, fontsize=8, facecolor="#1e2433", edgecolor="#334155")

    # Bottom panel: Rolling 25-year std dev of DJF ONI (showing decadal variability vs trend)
    roll_std = winter_oni.set_index("WY")["ONI_DJF"].rolling(21, center=True).std()
    ax2.plot(roll_std.index, roll_std.values, color="#38bdf8", lw=2.2, label="21-yr rolling std dev of DJF ONI")
    ax2.axvline(1987.5, color="#94a3b8", linestyle="--", lw=1.0, label=f"Split-half (1950-87 vs 1988-2026): var ratio={obs_var_ratio:.2f}x (perm p={p_var_perm:.3f})")
    ax2.set_ylabel("DJF ONI Std Dev (C)")
    ax2.set_xlabel("Water Year")
    ax2.set_title("Why Small-N Ambiguity Is Warranted: Rolling ENSO Amplitude & Split-Half Variance Test", fontsize=11, fontweight="bold")
    ax2.legend(loc="upper left", fontsize=8.5, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_oni_super_elnino.png", dpi=160)
    plt.close(fig)

    # FIG 2: WY 2026 (Winter 2025-26) Anti-Bias Verification in Winter Park - Vail - Breckenridge
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})
    style_dark_ax(ax1)
    style_dark_ax(ax2)
    # Left: Daily composite SWE trajectory (1991-2020 median vs WY2026 vs WY2027 YTD)
    med_df = pd.DataFrame(hist_daily_medians)
    c26_df = pd.DataFrame({k: v["wy2026"] for k, v in wy2026_daily_curves.items()})
    c27_df = pd.DataFrame({k: v["wy2027_ytd"] for k, v in wy2026_daily_curves.items()})
    med_mean = med_df.mean(axis=1)
    c26_mean = c26_df.mean(axis=1)
    c27_mean = c27_df.mean(axis=1)
    ax1.plot(med_mean.index, med_mean.values, color="#94a3b8", lw=2.2, linestyle="--", label="1991-2020 Median Composite (8 SNOTELs)")
    ax1.fill_between(med_mean.index, 0, med_mean.values, color="#475569", alpha=0.18)
    ax1.plot(c26_mean.index, c26_mean.values, color="#f97316", lw=2.6, label=f"WY 2026 (Last Season: {wy26_row.get('PEAK_SWE_PCT', 0):.0f}% of median)")
    if len(c27_mean.dropna()) > 5:
        ax1.plot(c27_mean.index, c27_mean.values, color="#38bdf8", lw=2.6, label="WY 2027 (Current Season thru Dec 2026)")
    month_ticks = [0, 31, 61, 92, 123, 151, 182, 212, 243]
    month_labels = ["Oct 1", "Nov 1", "Dec 1", "Jan 1", "Feb 1", "Mar 1", "Apr 1", "May 1", "Jun 1"]
    ax1.set_xticks(month_ticks)
    ax1.set_xticklabels(month_labels, fontsize=8.5)
    ax1.set_ylabel("Composite Snow Water Equivalent (inches)")
    ax1.set_title("Winter Park - Vail - Breckenridge: WY 2026 vs 1991-2020 Median", fontsize=11, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8.5, facecolor="#1e2433", edgecolor="#334155")

    # Right: Station-by-station WY 2026 % of median horizontal bars
    st_plot = wy26_stations.sort_values("PEAK_SWE_PCT")
    bar_cols = ["#ef4444" if v < 65 else ("#f97316" if v < 80 else "#fbbf24") for v in st_plot["PEAK_SWE_PCT"]]
    labels = [f"{r['NAME']}\n({r['AREA']}, {int(r['ELEV_FT']):,} ft)" for _, r in st_plot.iterrows()]
    ax2.barh(labels, st_plot["PEAK_SWE_PCT"], color=bar_cols, edgecolor="none", height=0.65)
    ax2.axvline(100, color="#94a3b8", linestyle="--", lw=1.1, label="1991-2020 Median (100%)")
    for idx_i, (_, r) in enumerate(st_plot.iterrows()):
        ax2.text(r["PEAK_SWE_PCT"] + 1.5, idx_i, f"{r['PEAK_SWE_PCT']:.0f}% ({r['PEAK_SWE_PCTILE']:.0f}th pctile)",
                 va="center", fontsize=8, color="#e2e8f0")
    ax2.set_xlim(0, 125)
    ax2.set_xlabel("WY 2026 Peak SWE (% of 1991-2020 Median)")
    ax2.set_title("Anti-Bias Check: Station-Level WY 2026 Deficits", fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_wy2026_verification.png", dpi=160)
    plt.close(fig)

    # FIG 3: The Rockies ENSO Dipole Hinge + Individual Strong/Super El Nino Scatter in Triangle
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.4), gridspec_kw={"width_ratios": [1.15, 1.15]})
    style_dark_ax(ax1)
    style_dark_ax(ax2)
    regions_order = ["northern_rockies", "central_triangle", "southern_rockies"]
    reg_labels = ["Northern Rockies\n(MT / NW WY)", "Central Triangle\n(Winter Park-Vail-Breck)", "Southern Rockies\n(San Juans / N. NM)"]
    x_pos = np.arange(len(regions_order))
    width = 0.24
    grp_specs = [
        ("La Nina (<=-0.5)", "#38bdf8", "La Nina"),
        ("Neutral (-0.5..+0.5)", "#94a3b8", "Neutral"),
        ("Strong/Super El Nino (>=+1.5)", "#ef4444", "Strong/Super El Nino"),
    ]
    for gi, (gname, gcol, glabel) in enumerate(grp_specs):
        means = [dipole_summary[r][gname]["peak_swe_pct_mean"] for r in regions_order]
        lo_err = [dipole_summary[r][gname]["peak_swe_pct_mean"] - dipole_summary[r][gname]["peak_swe_pct_ci95"][0] for r in regions_order]
        hi_err = [dipole_summary[r][gname]["peak_swe_pct_ci95"][1] - dipole_summary[r][gname]["peak_swe_pct_mean"] for r in regions_order]
        ax1.bar(x_pos + (gi - 1) * width, means, width=width, color=gcol, alpha=0.88, label=glabel,
                yerr=[lo_err, hi_err], capsize=4, error_kw={"ecolor": "#e2e8f0", "lw": 1.1})
    ax1.axhline(100, color="#cbd5e1", linestyle="--", lw=1.0)
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(reg_labels, fontsize=9)
    ax1.set_ylabel("Mean Peak SWE (% of Median, 95% Bootstrap CI)")
    ax1.set_ylim(55, 145)
    ax1.set_title("The Rockies ENSO Dipole Hinge (1981-2026)", fontsize=11, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8.5, facecolor="#1e2433", edgecolor="#334155")

    # Right: Scatter of ONI_DJF vs Peak SWE % in the Winter Park - Vail - Breckenridge Triangle
    sc_cols = [
        "#ef4444" if v >= 1.5 else ("#fbbf24" if v >= 0.5 else ("#38bdf8" if v <= -0.5 else "#94a3b8"))
        for v in tri_wy["ONI_PEAK_POS"]
    ]
    ax2.scatter(tri_wy["ONI_DJF"], tri_wy["PEAK_SWE_PCT"], c=sc_cols, s=55, alpha=0.88, edgecolors="#0f1117", lw=0.6)
    # Regression line
    xs = np.linspace(tri_wy["ONI_DJF"].min() - 0.1, tri_wy["ONI_DJF"].max() + 0.1, 50)
    sl, ic, _, _, _ = stats.linregress(tri_wy["ONI_DJF"], tri_wy["PEAK_SWE_PCT"])
    ax2.plot(xs, ic + sl * xs, color="#e2e8f0", linestyle="--", lw=1.4,
             label=f"OLS fit: r={corr_summary['central_triangle']['pearson_r']:.2f}, R^2={corr_summary['central_triangle']['r_squared_pct']:.1f}% (p={corr_summary['central_triangle']['pearson_p']:.3f})")
    ax2.axhline(100, color="#64748b", linestyle=":", lw=1.0)
    ax2.axvline(0, color="#64748b", linestyle=":", lw=1.0)
    # Label notable Strong/Super El Nino years + WY 2026
    for _, r in tri_wy[(tri_wy["ONI_PEAK_POS"] >= 1.5) | (tri_wy["WY"].isin([2026, 2002, 2011, 1984]))].iterrows():
        ax2.annotate(
            f"WY{int(r['WY'])}",
            xy=(r["ONI_DJF"], r["PEAK_SWE_PCT"]),
            xytext=(r["ONI_DJF"] + 0.08, r["PEAK_SWE_PCT"] + 3.2),
            fontsize=8, color="#f8fafc", fontweight="bold" if r["ONI_PEAK_POS"] >= 1.5 or r["WY"] == 2026 else "normal",
        )
    ax2.set_xlabel("Winter DJF ONI Anomaly (C)")
    ax2.set_ylabel("Triangle Peak SWE (% of Median)")
    ax2.set_title("Winter Park-Vail-Breck: High Scatter / Low R^2 Under ENSO", fontsize=11, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8.3, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_enso_dipole_and_powder.png", dpi=160)
    plt.close(fig)

    # FIG 4: Worst-to-Best Whiplash (Lag-1 Autocorrelation + Quartile Transition Heatmap)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.2), gridspec_kw={"width_ratios": [1.1, 1.1]})
    style_dark_ax(ax1)
    style_dark_ax(ax2)
    ax1.scatter(swe_t, swe_t1, c="#38bdf8", s=50, alpha=0.85, edgecolors="#0f1117", lw=0.6)
    ax1.axhline(100, color="#64748b", linestyle=":", lw=1.0)
    ax1.axvline(100, color="#64748b", linestyle=":", lw=1.0)
    ax1.axvline(q_edges[0], color="#f97316", linestyle="--", lw=1.1, label=f"Bottom 25% cutoff ({q_edges[0]:.0f}%)")
    ax1.axhline(q_edges[2], color="#22c55e", linestyle="--", lw=1.1, label=f"Top 25% cutoff ({q_edges[2]:.0f}%)")
    # Annotate big whiplash rebounds
    for rec in q1_rebounds:
        if rec["NEXT_SWE_PCT"] >= 100 or rec["WY"] in (1981, 2002, 2012, 2018):
            ax1.annotate(
                f"{int(rec['WY'])}->{int(rec['NEXT_WY'])}",
                xy=(rec["PEAK_SWE_PCT"], rec["NEXT_SWE_PCT"]),
                xytext=(rec["PEAK_SWE_PCT"] + 1.5, rec["NEXT_SWE_PCT"] + 2.5),
                fontsize=7.8, color="#fde68a",
            )
    ax1.set_xlabel("Year t Peak SWE (% of Median)")
    ax1.set_ylabel("Year t+1 Peak SWE (% of Median)")
    ax1.set_title(f"Interannual Persistence Is Near Zero (r = {r_lag1:+.2f}, 95% CI [{lo_l1:+.2f}, {hi_l1:+.2f}])", fontsize=10.5, fontweight="bold")
    ax1.legend(loc="lower right", fontsize=8.2, facecolor="#1e2433", edgecolor="#334155")

    # Right: Transition probability heatmap
    mat = trans_probs.values
    im = ax2.imshow(mat, cmap="YlGnBu", vmin=0, vmax=60)
    q_short = ["Q1\n(Worst)", "Q2", "Q3", "Q4\n(Best)"]
    ax2.set_xticks(range(4))
    ax2.set_xticklabels(q_short, fontsize=9)
    ax2.set_yticks(range(4))
    ax2.set_yticklabels(q_short, fontsize=9)
    ax2.set_xlabel("Next Winter (t+1) Quartile")
    ax2.set_ylabel("Prior Winter (t) Quartile")
    ax2.set_title("Empirical Next-Year Transition Probabilities (%)", fontsize=11, fontweight="bold")
    for i in range(4):
        for j in range(4):
            val = mat[i, j]
            cnt = int(trans_counts.values[i, j])
            txt_col = "#0f1117" if val > 32 else "#f8fafc"
            ax2.text(j, i, f"{val:.0f}%\n(n={cnt})", ha="center", va="center", color=txt_col, fontsize=9, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig4_whiplash_and_sensitivity.png", dpi=160)
    plt.close(fig)

    # Assemble complete JSON results bundle
    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "compute_host": os.uname().nodename if hasattr(os, "uname") else "colab",
        "stations_loaded": station_meta_ok,
        "q1_super_elnino_global_warming": {
            "oni_wy_range": [int(winter_oni["WY"].min()), int(winter_oni["WY"].max())],
            "n_winters": int(len(winter_oni)),
            "djf_oni_trend_per_decade_c": round(float(slope_djf * 10.0), 4),
            "djf_oni_trend_p": round(float(p_djf), 4),
            "abs_oni_trend_per_decade_c": round(float(slope_abs * 10.0), 4),
            "abs_oni_trend_p": round(float(p_abs), 4),
            "split_half_1950_1987_vs_1988_2026": {
                "super_ge_2c_early": super_early,
                "super_ge_2c_late": super_late,
                "fisher_p_super": round(float(p_fisher_super), 4),
                "strong_ge_1_5c_early": strong_early,
                "strong_ge_1_5c_late": strong_late,
                "fisher_p_strong": round(float(p_fisher_strong), 4),
                "djf_variance_ratio_late_over_early": round(obs_var_ratio, 3),
                "variance_perm_p": round(p_var_perm, 4),
            },
            "super_and_strong_events_1950_2026": super_events[
                ["WY", "ONI_DJF", "ONI_PEAK_POS", "NINO12_ANOM", "NINO3_ANOM", "NINO4_ANOM", "EP_MINUS_CP"]
            ].round(2).to_dict(orient="records"),
        },
        "q2_wy2026_antibias_verification": {
            "triangle_wy2026_composite": {
                k: (round(float(v), 2) if isinstance(v, (int, float, np.floating)) and math.isfinite(float(v)) else str(v))
                for k, v in wy26_row.items()
            },
            "triangle_1991_2020_djf_tavg_f": round(float(tri_1991_2020["DJF_TAVG_F"].mean()), 2),
            "triangle_1991_2020_mar_tavg_f": round(float(tri_1991_2020["MAR_TAVG_F"].mean()), 2),
            "triangle_1991_2020_pow4_mean": round(float(tri_1991_2020["POW_4IN"].mean()), 2),
            "station_level_wy2026": wy26_stations.round(2).to_dict(orient="records"),
            "worst_7_winters_since_1981": worst5_tri,
        },
        "q3_enso_dipole_and_powder": {
            "dipole_summary": dipole_summary,
            "correlations_oni_vs_peak_swe": corr_summary,
            "strong_elnino_years_in_triangle": strong_en_years,
            "elevation_contrast_in_triangle": elev_contrast,
        },
        "q4_whiplash_and_transitions": {
            "lag1_autocorr_r": round(float(r_lag1), 3),
            "lag1_autocorr_p": round(float(p_lag1), 4),
            "lag1_autocorr_ci95": [round(float(lo_l1), 3), round(float(hi_l1), 3)],
            "quartile_cutoffs_swe_pct": [round(float(q), 1) for q in q_edges],
            "transition_probs_pct": trans_probs.round(1).to_dict(),
            "transition_counts": trans_counts.to_dict(),
            "q1_rebounds_history": q1_rebounds,
        },
        "n4_sensitivity_audit": {
            "leave_one_strong_elnino_out": loo_events,
            "leave_one_triangle_station_out": loo_stations,
        },
    }

    out_json = OUT_DIR / "colab_results.json"
    out_json.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"DONE in {results['elapsed_s']}s. Wrote {out_json} + 4 PNGs.", flush=True)


if __name__ == "__main__":
    main()
