#!/usr/bin/env python3
"""Phase-2 Remote Google Colab Empirical Expansion Worker:
  Path A: 90-year historical extension via USDA NRCS Manual Snow Courses (1936-2026)
  Path B: Multi-index teleconnection interaction & LOOCV/Ridge anti-overfitting audit
          (NOAA PSL PDO, PNA, AO, NAO, QBO + ERSSTv5 EP/CP orthogonal indices)
          explicitly separating Concurrent Winter Explanation vs Autumn Lead Forecast Skill!
  Path C: Resort micro-geography inside Winter Park - Vail - Breckenridge
          (mid-winter vs spring surge, EP vs CP El Nino, resort differentials)
  Path D: Empirical ERSSTv5 equatorial Pacific cold-tongue gradient test (1982-2026)

100% public data. Deterministic PRNG seed = 20261221.
"""
from __future__ import annotations

import json
import math
import os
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

OUT_DIR = Path(os.environ.get("OUT_DIR", "/content/elnino_phase2_out" if Path("/content").exists() else "./outputs/phase2"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261221)


def http_get_text(url: str, timeout: int = 45, retries: int = 4) -> str:
    last_exc = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Colab-Phase2-Research/1.0)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(2.0 * (attempt + 1))
    raise last_exc


def fetch_psl_monthly_table(url: str, name: str) -> pd.DataFrame:
    """Parse standard NOAA PSL monthly table format (YYYY m1 m2 ... m12)."""
    txt = http_get_text(url, timeout=45)
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 13 and parts[0].isdigit() and 1850 <= int(parts[0]) <= 2030:
            yr = int(parts[0])
            for m in range(1, 13):
                try:
                    val = float(parts[m])
                    if abs(val) > 90.0:  # PSL missing codes: -99.9, -999, -9.99e33
                        val = np.nan
                    rows.append({"YR": yr, "MON": m, name: val})
                except ValueError:
                    rows.append({"YR": yr, "MON": m, name: np.nan})
    return pd.DataFrame(rows)


def fetch_noaa_oni() -> pd.DataFrame:
    txt = http_get_text("https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt")
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1].isdigit():
            try:
                rows.append({"SEAS": parts[0], "YR": int(parts[1]), "ANOM": float(parts[3])})
            except ValueError:
                continue
    df = pd.DataFrame(rows)
    wy_col = []
    for _, r in df.iterrows():
        s, y = r["SEAS"], int(r["YR"])
        if s in ("OND", "NDJ"):
            wy_col.append(y + 1)
        elif s in ("DJF", "JFM", "FMA"):
            wy_col.append(y)
        else:
            wy_col.append(-1)
    df["WY"] = wy_col
    df = df[df["WY"] > 0]
    recs = []
    for wy, g in df.groupby("WY"):
        djf = g[g["SEAS"] == "DJF"]["ANOM"]
        ond = g[g["SEAS"] == "OND"]["ANOM"]
        core = g[g["SEAS"].isin(["OND", "NDJ", "DJF", "JFM"])]["ANOM"]
        if len(core) == 0:
            continue
        recs.append({
            "WY": int(wy),
            "ONI_DJF": float(djf.iloc[0]) if len(djf) else float(core.mean()),
            "ONI_OND": float(ond.iloc[0]) if len(ond) else np.nan,
            "ONI_PEAK_POS": float(core.max()),
        })
    return pd.DataFrame(recs).sort_values("WY").reset_index(drop=True)


def fetch_noaa_sstoi() -> pd.DataFrame:
    txt = http_get_text("https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices")
    rows = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 10 and parts[0].isdigit() and parts[1].isdigit():
            try:
                rows.append({
                    "YR": int(parts[0]), "MON": int(parts[1]),
                    "NINO12_ANOM": float(parts[3]), "NINO3_ANOM": float(parts[5]),
                    "NINO4_ANOM": float(parts[7]), "NINO34_ANOM": float(parts[9]),
                })
            except ValueError:
                continue
    return pd.DataFrame(rows)


def discover_triangle_snow_courses() -> list[dict]:
    """Query USDA NRCS AWDB REST API for all :CO:SNOW manual snow courses in the
    Winter Park - Vail - Breckenridge bounding box (lat 39.25..40.05, lon -106.7..-105.5)."""
    url = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:CO:SNOW"
    raw = json.loads(http_get_text(url, timeout=60))
    found = []
    for st in raw:
        lat = st.get("latitude")
        lon = st.get("longitude")
        if lat is None or lon is None:
            continue
        if 39.25 <= float(lat) <= 40.05 and -106.70 <= float(lon) <= -105.50:
            begin_yr = int(str(st.get("beginDate", "2099"))[:4])
            end_yr = int(str(st.get("endDate", "1900"))[:4])
            if begin_yr <= 1955 and end_yr >= 2015:
                found.append({
                    "triplet": st["stationTriplet"],
                    "name": st.get("name", st["stationTriplet"]),
                    "elev_ft": st.get("elevation", None),
                    "lat": round(float(lat), 3),
                    "lon": round(float(lon), 3),
                    "begin_yr": begin_yr,
                    "end_yr": end_yr,
                })
    return sorted(found, key=lambda x: x["begin_yr"])


def fetch_snow_course_apr1(triplet: str) -> pd.DataFrame:
    """Fetch April 1 manual snow course WTEQ measurements (1936-2026) via NRCS AWDB REST API.
    For duration=MONTHLY, AWDB returns objects with integer keys {'month': 4, 'year': 1950, 'value': 15.5}.
    """
    base = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
    params = urllib.parse.urlencode({
        "stationTriplets": triplet,
        "elements": "WTEQ",
        "duration": "MONTHLY",
        "beginDate": "1935-01-01",
        "endDate": "2026-06-01",
    })
    raw = json.loads(http_get_text(f"{base}?{params}", timeout=60))
    if not raw or not raw[0].get("data"):
        return pd.DataFrame()
    vals = raw[0]["data"][0].get("values", [])
    rows = []
    for v in vals:
        val = v.get("value")
        if val is None:
            continue
        if v.get("month") == 4 and v.get("year") is not None:
            rows.append({"WY": int(v["year"]), "APR1_SWE": float(val)})
        elif isinstance(v.get("date"), str) and len(v["date"]) >= 7 and v["date"][5:7] == "04":
            rows.append({"WY": int(v["date"][:4]), "APR1_SWE": float(val)})
    return pd.DataFrame(rows).drop_duplicates(subset=["WY"]).sort_values("WY") if rows else pd.DataFrame()


def fetch_snotel_daily(triplet: str) -> pd.DataFrame:
    base = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
    params = urllib.parse.urlencode({
        "stationTriplets": triplet,
        "elements": "WTEQ,TAVG",
        "duration": "DAILY",
        "beginDate": "1980-10-01",
        "endDate": "2026-12-20",
    })
    raw = json.loads(http_get_text(f"{base}?{params}", timeout=60))
    if not raw:
        return pd.DataFrame()
    smap = {}
    for blk in raw[0].get("data", []):
        code = blk.get("stationElement", {}).get("elementCode")
        vals = blk.get("values", [])
        if code and vals:
            smap[code] = {v["date"]: v.get("value") for v in vals if "date" in v}
    if not smap:
        return pd.DataFrame()
    df = pd.DataFrame(smap)
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    for c in ["WTEQ", "TAVG"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def summarize_snotel_wy(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["WY"] = np.where(d.index.month >= 10, d.index.year + 1, d.index.year)
    d["M"] = d.index.month
    d["D"] = d.index.day
    rows = []
    for wy, g in d.groupby("WY"):
        if wy < 1981 or wy > 2026:
            continue
        if g[g["M"].isin([11, 12, 1, 2, 3, 4])]["WTEQ"].notna().sum() < 120:
            continue
        peak = float(g["WTEQ"].max())
        mar1 = g[(g["M"] == 3) & (g["D"].between(1, 5))]["WTEQ"].dropna()
        apr1 = g[(g["M"] == 4) & (g["D"].between(1, 5))]["WTEQ"].dropna()
        mar1_v = float(mar1.iloc[0]) if len(mar1) else np.nan
        apr1_v = float(apr1.iloc[0]) if len(apr1) else np.nan
        rows.append({
            "WY": int(wy), "PEAK_SWE": peak, "MAR1_SWE": mar1_v, "APR1_SWE": apr1_v,
            "SPRING_GAIN": (apr1_v - mar1_v) if (pd.notna(apr1_v) and pd.notna(mar1_v)) else np.nan,
        })
    out = pd.DataFrame(rows)
    base = out[(out["WY"] >= 1991) & (out["WY"] <= 2020)]
    med_p = float(base["PEAK_SWE"].median())
    med_m = float(base["MAR1_SWE"].median())
    out["PEAK_SWE_PCT"] = 100.0 * out["PEAK_SWE"] / med_p
    out["MAR1_SWE_PCT"] = 100.0 * out["MAR1_SWE"] / med_m
    return out


def loocv_ridge(X: np.ndarray, y: np.ndarray, alpha: float = 5.0) -> dict:
    """Strict Leave-One-Year-Out Cross-Validation for standardized Ridge regression.
    Returns in-sample R^2, LOOCV R^2 (can be negative when model overfits!), RMSE, and permutation p-value.
    """
    n, p = X.shape
    preds = np.empty(n)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        Xtr, ytr = X[mask], y[mask]
        mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0) + 1e-12
        Xtr_s = (Xtr - mu) / sd
        Xte_s = (X[i] - mu) / sd
        y_mu = ytr.mean()
        w = np.linalg.solve(Xtr_s.T @ Xtr_s + alpha * np.eye(p), Xtr_s.T @ (ytr - y_mu))
        preds[i] = y_mu + float(Xte_s @ w)
    ss_res = float(np.sum((y - preds) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2_cv = 1.0 - ss_res / ss_tot

    # In-sample fit on all data
    mu, sd = X.mean(axis=0), X.std(axis=0) + 1e-12
    Xs = (X - mu) / sd
    w_all = np.linalg.solve(Xs.T @ Xs + alpha * np.eye(p), Xs.T @ (y - y.mean()))
    y_hat = y.mean() + Xs @ w_all
    r2_in = 1.0 - float(np.sum((y - y_hat) ** 2)) / ss_tot

    # Permutation test on LOOCV R^2 (2000 perms for fast exact p)
    n_perm = 2000
    perm_r2 = np.empty(n_perm)
    for k in range(n_perm):
        yp = RNG.permutation(y)
        p_preds = np.empty(n)
        for i in range(n):
            mask = np.ones(n, dtype=bool)
            mask[i] = False
            Xtr, ytr = X[mask], yp[mask]
            m2, s2 = Xtr.mean(axis=0), Xtr.std(axis=0) + 1e-12
            Xtr_s = (Xtr - m2) / s2
            w2 = np.linalg.solve(Xtr_s.T @ Xtr_s + alpha * np.eye(p), Xtr_s.T @ (ytr - ytr.mean()))
            p_preds[i] = ytr.mean() + float(((X[i] - m2) / s2) @ w2)
        perm_r2[k] = 1.0 - float(np.sum((yp - p_preds) ** 2)) / float(np.sum((yp - yp.mean()) ** 2))
    p_cv = float(np.mean(perm_r2 >= r2_cv))
    return {
        "n_years": int(n),
        "n_features": int(p),
        "alpha": float(alpha),
        "r2_in_sample_pct": round(r2_in * 100.0, 2),
        "r2_loocv_pct": round(r2_cv * 100.0, 2),
        "rmse_loocv_pct_pts": round(math.sqrt(ss_res / n), 2),
        "loocv_perm_p": round(p_cv, 4),
        "std_weights": [round(float(v), 3) for v in w_all],
    }


def style_dark_ax(ax):
    ax.set_facecolor("#161b26")
    ax.tick_params(colors="#cbd5e1", labelsize=9)
    for sp in ax.spines.values():
        sp.set_color("#334155")
    ax.grid(True, color="#263044", linestyle="--", linewidth=0.6, alpha=0.7)


def main():
    t0 = time.time()
    print("[1/5] Fetching NOAA ONI, ERSSTv5, and PSL teleconnection indices (PDO, PNA, AO, NAO, QBO)...", flush=True)
    oni = fetch_noaa_oni()
    sstoi = fetch_noaa_sstoi()

    psl_urls = {
        "PDO": "https://psl.noaa.gov/data/correlation/pdo.data",
        "PNA": "https://psl.noaa.gov/data/correlation/pna.data",
        "AO":  "https://psl.noaa.gov/data/correlation/ao.data",
        "NAO": "https://psl.noaa.gov/data/correlation/nao.data",
        "QBO": "https://psl.noaa.gov/data/correlation/qbo.data",
    }
    psl_dfs = {}
    for k, u in psl_urls.items():
        try:
            dfk = fetch_psl_monthly_table(u, k)
            psl_dfs[k] = dfk
            valid = dfk.dropna(subset=[k])
            print(f"  OK PSL {k}: {len(valid)} months ({int(valid['YR'].min())}-{int(valid['YR'].max())})", flush=True)
        except Exception as exc:
            print(f"  ERR PSL {k}: {exc}", flush=True)

    # Build seasonal Water Year features: AUTUMN (OND of WY-1) vs WINTER (DJF of WY)
    def seasonal_wy(df: pd.DataFrame, col: str) -> pd.DataFrame:
        d = df.dropna(subset=[col]).copy()
        # Autumn OND -> belongs to WY = YR + 1
        ond = d[d["MON"].isin([10, 11, 12])].copy()
        ond["WY"] = ond["YR"] + 1
        ond_g = ond.groupby("WY")[col].mean().rename(f"{col}_OND")
        # Winter DJF -> Dec belongs to YR+1, Jan/Feb belong to YR
        djf = d[d["MON"].isin([12, 1, 2])].copy()
        djf["WY"] = np.where(djf["MON"] == 12, djf["YR"] + 1, djf["YR"])
        djf_g = djf.groupby("WY")[col].mean().rename(f"{col}_DJF")
        # Spring MA -> Mar/Apr belong to YR
        ma = d[d["MON"].isin([3, 4])].copy()
        ma["WY"] = ma["YR"]
        ma_g = ma.groupby("WY")[col].mean().rename(f"{col}_MA")
        return pd.concat([ond_g, djf_g, ma_g], axis=1).reset_index()

    indices_wy = oni.copy()
    for k, dfk in psl_dfs.items():
        indices_wy = indices_wy.merge(seasonal_wy(dfk, k), on="WY", how="left")

    # ERSSTv5 EP vs CP + Cold Tongue Gradient (1982-2026)
    sst_djf = sstoi[sstoi["MON"].isin([12, 1, 2])].copy()
    sst_djf["WY"] = np.where(sst_djf["MON"] == 12, sst_djf["YR"] + 1, sst_djf["YR"])
    sst_wy = sst_djf.groupby("WY")[["NINO12_ANOM", "NINO3_ANOM", "NINO4_ANOM", "NINO34_ANOM"]].mean().reset_index()
    # Takahashi-like EP vs CP proxy: EP = Nino3 - 0.5*Nino4, CP = Nino4 - 0.5*Nino3
    sst_wy["EP_INDEX"] = sst_wy["NINO3_ANOM"] - 0.5 * sst_wy["NINO4_ANOM"]
    sst_wy["CP_INDEX"] = sst_wy["NINO4_ANOM"] - 0.5 * sst_wy["NINO3_ANOM"]
    # Cold-tongue zonal gradient proxy: West-minus-East (Nino4 - Nino1+2 and Nino4 - Nino3)
    sst_wy["GRAD_N4_MINUS_N12"] = sst_wy["NINO4_ANOM"] - sst_wy["NINO12_ANOM"]
    sst_wy["GRAD_N4_MINUS_N3"] = sst_wy["NINO4_ANOM"] - sst_wy["NINO3_ANOM"]

    # Also Autumn OND EP/CP for lead-time forecast
    sst_ond = sstoi[sstoi["MON"].isin([10, 11, 12])].copy()
    sst_ond["WY"] = sst_ond["YR"] + 1
    sst_ond_wy = sst_ond.groupby("WY")[["NINO3_ANOM", "NINO4_ANOM"]].mean().reset_index()
    sst_ond_wy["EP_OND"] = sst_ond_wy["NINO3_ANOM"] - 0.5 * sst_ond_wy["NINO4_ANOM"]
    sst_ond_wy["CP_OND"] = sst_ond_wy["NINO4_ANOM"] - 0.5 * sst_ond_wy["NINO3_ANOM"]

    indices_wy = indices_wy.merge(sst_wy, on="WY", how="left").merge(sst_ond_wy[["WY", "EP_OND", "CP_OND"]], on="WY", how="left")

    # Latest 2026 autumn values (for WY 2027 current state!)
    latest_ond = {}
    for k, dfk in psl_dfs.items():
        sub26 = dfk[(dfk["YR"] == 2026) & (dfk["MON"].isin([9, 10, 11, 12]))].dropna(subset=[k])
        if len(sub26):
            latest_ond[k] = {
                "months": [int(m) for m in sub26["MON"].tolist()],
                "latest_val": round(float(sub26[k].iloc[-1]), 2),
                "autumn_mean": round(float(sub26[k].mean()), 2),
            }

    # --- PATH A: 90-Year Historical Extension via NRCS Manual Snow Courses ---
    print("[2/5] Path A: Discovering & fetching 1936-2026 NRCS Manual Snow Courses in the Triangle...", flush=True)
    courses = discover_triangle_snow_courses()
    print(f"  Found {len(courses)} long-record manual snow courses (<=1955 start) in triangle bbox.", flush=True)
    course_frames = []
    courses_loaded = []
    for c in courses[:12]:  # up to 12 longest-running courses
        try:
            cdf = fetch_snow_course_apr1(c["triplet"])
            if len(cdf) < 55:
                continue
            base = cdf[(cdf["WY"] >= 1991) & (cdf["WY"] <= 2020)]
            med = float(base["APR1_SWE"].median()) if len(base) >= 15 else float(cdf["APR1_SWE"].median())
            if med <= 0:
                continue
            cdf["APR1_PCT"] = 100.0 * cdf["APR1_SWE"] / med
            cdf["TRIPLET"] = c["triplet"]
            cdf["NAME"] = c["name"]
            course_frames.append(cdf)
            courses_loaded.append({**c, "n_apr1_years": int(len(cdf)), "min_wy": int(cdf["WY"].min()), "max_wy": int(cdf["WY"].max())})
            print(f"  OK SNOW {c['triplet']} ({c['name']}): {len(cdf)} yrs ({cdf['WY'].min()}..{cdf['WY'].max()})", flush=True)
        except Exception as exc:
            print(f"  ERR SNOW {c['triplet']}: {exc}", flush=True)

    snow90_wy = pd.concat(course_frames, ignore_index=True).groupby("WY").agg(
        APR1_PCT=("APR1_PCT", "mean"), N_COURSES=("TRIPLET", "nunique")
    ).reset_index()
    snow90_wy = snow90_wy[snow90_wy["N_COURSES"] >= 3].merge(indices_wy, on="WY", how="inner")
    r90, p90 = stats.pearsonr(snow90_wy["ONI_DJF"], snow90_wy["APR1_PCT"])
    strong90 = snow90_wy[snow90_wy["ONI_PEAK_POS"] >= 1.5]
    lanina90 = snow90_wy[snow90_wy["ONI_DJF"] <= -0.5]
    neutral90 = snow90_wy[(snow90_wy["ONI_DJF"] > -0.5) & (snow90_wy["ONI_DJF"] < 0.5)]

    # --- PATH B & C: SNOTEL Triangle (1981-2026) Multi-Index + Micro-Geography ---
    print("[3/5] Path B & C: Fetching 8 Central Triangle SNOTELs for Multi-Index LOOCV & Micro-Geography...", flush=True)
    tri_stations = [
        {"triplet": "335:CO:SNTL", "name": "Berthoud Summit", "resort": "Winter Park", "elev_ft": 11300},
        {"triplet": "842:CO:SNTL", "name": "Vail Mountain", "resort": "Vail", "elev_ft": 10290},
        {"triplet": "415:CO:SNTL", "name": "Copper Mountain", "resort": "Copper/Vail-Breck", "elev_ft": 10500},
        {"triplet": "531:CO:SNTL", "name": "Hoosier Pass", "resort": "Breckenridge", "elev_ft": 11600},
        {"triplet": "485:CO:SNTL", "name": "Fremont Pass", "resort": "Breckenridge/Copper", "elev_ft": 11400},
        {"triplet": "505:CO:SNTL", "name": "Grizzly Peak", "resort": "Loveland/Breck", "elev_ft": 11100},
        {"triplet": "564:CO:SNTL", "name": "Lake Eldora", "resort": "Front Range", "elev_ft": 9700},
        {"triplet": "538:CO:SNTL", "name": "Independence Pass", "resort": "Sawatch/Vail", "elev_ft": 10600},
    ]
    st_wy_list = []
    for st in tri_stations:
        sdf = fetch_snotel_daily(st["triplet"])
        swy = summarize_snotel_wy(sdf)
        swy["TRIPLET"] = st["triplet"]
        swy["NAME"] = st["name"]
        swy["RESORT"] = st["resort"]
        st_wy_list.append(swy)
    tri_all = pd.concat(st_wy_list, ignore_index=True)
    tri_comp = tri_all.groupby("WY").agg(
        PEAK_SWE_PCT=("PEAK_SWE_PCT", "mean"),
        MAR1_SWE_PCT=("MAR1_SWE_PCT", "mean"),
        SPRING_GAIN=("SPRING_GAIN", "mean"),
    ).reset_index().merge(indices_wy, on="WY", how="inner")

    # Individual univariate correlations (Concurrent Winter DJF vs Autumn Lead OND)
    univariate = {"concurrent_djf": {}, "lead_autumn_ond": {}}
    for col in ["ONI_DJF", "EP_INDEX", "CP_INDEX", "PDO_DJF", "PNA_DJF", "AO_DJF", "NAO_DJF", "QBO_DJF"]:
        if col in tri_comp.columns:
            sub = tri_comp[["PEAK_SWE_PCT", col]].dropna()
            if len(sub) >= 20:
                r, p = stats.pearsonr(sub[col], sub["PEAK_SWE_PCT"])
                univariate["concurrent_djf"][col] = {"n": int(len(sub)), "r": round(float(r), 3), "r2_pct": round(float(r**2*100), 2), "p": round(float(p), 4)}
    for col in ["ONI_OND", "EP_OND", "CP_OND", "PDO_OND", "PNA_OND", "AO_OND", "NAO_OND", "QBO_OND"]:
        if col in tri_comp.columns:
            sub = tri_comp[["PEAK_SWE_PCT", col]].dropna()
            if len(sub) >= 20:
                r, p = stats.pearsonr(sub[col], sub["PEAK_SWE_PCT"])
                univariate["lead_autumn_ond"][col] = {"n": int(len(sub)), "r": round(float(r), 3), "r2_pct": round(float(r**2*100), 2), "p": round(float(p), 4)}

    # Also test Spring Gain (Mar-Apr SWE gain) vs ONI_DJF, EP_INDEX, PNA_DJF, AO_DJF!
    spring_corrs = {}
    for col in ["ONI_DJF", "EP_INDEX", "CP_INDEX", "PDO_DJF", "PNA_DJF", "AO_DJF"]:
        if col in tri_comp.columns:
            sub = tri_comp[["SPRING_GAIN", col]].dropna()
            if len(sub) >= 20:
                r, p = stats.pearsonr(sub[col], sub["SPRING_GAIN"])
                spring_corrs[col] = {"n": int(len(sub)), "r": round(float(r), 3), "r2_pct": round(float(r**2*100), 2), "p": round(float(p), 4)}

    # Multi-index LOOCV Ridge models:
    # Model 1: ONI alone
    # Model 2: Concurrent Winter Physical Explanation (ONI_DJF, PDO_DJF, PNA_DJF, AO_DJF, NAO_DJF, QBO_DJF)
    # Model 3: Pre-Season Autumn Forecast Lead (ONI_OND, PDO_OND, PNA_OND, AO_OND, QBO_OND)
    # Model 4: Concurrent Physical Explanation on 90-Year Snow Course record (1950-2026)
    print("[4/5] Running strict LOOCV Ridge & permutation tests (anti-overfitting audit)...", flush=True)
    m_oni_sub = tri_comp[["PEAK_SWE_PCT", "ONI_DJF"]].dropna()
    cv_oni = loocv_ridge(m_oni_sub[["ONI_DJF"]].values, m_oni_sub["PEAK_SWE_PCT"].values, alpha=1.0)

    conc_cols = [c for c in ["ONI_DJF", "PDO_DJF", "PNA_DJF", "AO_DJF", "NAO_DJF", "QBO_DJF"] if c in tri_comp.columns]
    m_conc = tri_comp[["PEAK_SWE_PCT"] + conc_cols].dropna()
    cv_conc = loocv_ridge(m_conc[conc_cols].values, m_conc["PEAK_SWE_PCT"].values, alpha=8.0)
    cv_conc["features"] = conc_cols

    lead_cols = [c for c in ["ONI_OND", "PDO_OND", "PNA_OND", "AO_OND", "NAO_OND", "QBO_OND"] if c in tri_comp.columns]
    m_lead = tri_comp[["PEAK_SWE_PCT"] + lead_cols].dropna()
    cv_lead = loocv_ridge(m_lead[lead_cols].values, m_lead["PEAK_SWE_PCT"].values, alpha=8.0)
    cv_lead["features"] = lead_cols

    conc90_cols = [c for c in ["ONI_DJF", "PDO_DJF", "PNA_DJF", "AO_DJF", "NAO_DJF"] if c in snow90_wy.columns]
    m_conc90 = snow90_wy[["APR1_PCT"] + conc90_cols].dropna()
    cv_conc90 = loocv_ridge(m_conc90[conc90_cols].values, m_conc90["APR1_PCT"].values, alpha=10.0)
    cv_conc90["features"] = conc90_cols

    # --- PATH C: Resort Micro-Geography (Winter Park vs Vail vs Breckenridge) ---
    pivot_peak = tri_all.pivot_table(index="WY", columns="NAME", values="PEAK_SWE_PCT").merge(indices_wy, on="WY", how="inner")
    pivot_spr = tri_all.pivot_table(index="WY", columns="NAME", values="SPRING_GAIN").merge(indices_wy, on="WY", how="inner")
    microgeo = {}
    for st_name in ["Berthoud Summit", "Vail Mountain", "Hoosier Pass", "Copper Mountain"]:
        sub = pivot_peak[[st_name, "ONI_DJF", "ONI_PEAK_POS", "PNA_DJF", "AO_DJF", "PDO_DJF", "EP_INDEX", "CP_INDEX"]].dropna(subset=[st_name, "ONI_DJF"])
        spr = pivot_spr[[st_name, "ONI_DJF", "ONI_PEAK_POS"]].dropna(subset=[st_name, "ONI_DJF"])
        r_oni, p_oni = stats.pearsonr(sub["ONI_DJF"], sub[st_name])
        sub_pna = sub.dropna(subset=["PNA_DJF"])
        r_pna, p_pna = stats.pearsonr(sub_pna["PNA_DJF"], sub_pna[st_name])
        sub_ao = sub.dropna(subset=["AO_DJF"])
        r_ao, p_ao = stats.pearsonr(sub_ao["AO_DJF"], sub_ao[st_name])
        microgeo[st_name] = {
            "strong_en_peak_pct": round(float(sub[sub["ONI_PEAK_POS"] >= 1.5][st_name].mean()), 2),
            "la_nina_peak_pct": round(float(sub[sub["ONI_DJF"] <= -0.5][st_name].mean()), 2),
            "strong_en_spring_gain_in": round(float(spr[spr["ONI_PEAK_POS"] >= 1.5][st_name].mean()), 2),
            "la_nina_spring_gain_in": round(float(spr[spr["ONI_DJF"] <= -0.5][st_name].mean()), 2),
            "r_oni": round(float(r_oni), 3), "p_oni": round(float(p_oni), 4),
            "r_pna": round(float(r_pna), 3), "p_pna": round(float(p_pna), 4),
            "r_ao":  round(float(r_ao), 3),  "p_ao":  round(float(p_ao), 4),
        }

    # --- PATH D: ERSSTv5 Equatorial Pacific Cold-Tongue Gradient (1982-2026) ---
    ct = sst_wy.dropna(subset=["GRAD_N4_MINUS_N12", "GRAD_N4_MINUS_N3"]).copy()
    sl_12, ic_12, r_12, p_12, _ = stats.linregress(ct["WY"], ct["GRAD_N4_MINUS_N12"])
    sl_3, ic_3, r_3, p_3, _ = stats.linregress(ct["WY"], ct["GRAD_N4_MINUS_N3"])

    # --- [5/5] Render 3 Phase-2 Publication Figures ---
    print("[5/5] Rendering 3 Phase-2 figures...", flush=True)
    plt.rcParams.update({
        "figure.facecolor": "#0f1117", "axes.facecolor": "#161b26",
        "text.color": "#e6e9ef", "axes.labelcolor": "#cbd5e1",
        "xtick.color": "#cbd5e1", "ytick.color": "#cbd5e1", "font.size": 10,
    })

    # FIG 5: 90-Year Snow Course Extension (1950-2026 ONI overlap) + All 9 Strong/Super El Ninos
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.2), gridspec_kw={"width_ratios": [1.3, 1.0]})
    style_dark_ax(ax1); style_dark_ax(ax2)
    cols90 = ["#ef4444" if v >= 1.5 else ("#fbbf24" if v >= 0.5 else ("#38bdf8" if v <= -0.5 else "#64748b")) for v in snow90_wy["ONI_PEAK_POS"]]
    ax1.bar(snow90_wy["WY"], snow90_wy["APR1_PCT"], color=cols90, width=0.8, alpha=0.88)
    ax1.axhline(100, color="#cbd5e1", linestyle="--", lw=1.0)
    for _, r in strong90.iterrows():
        ax1.annotate(f"{int(r['WY'])}", xy=(r["WY"], r["APR1_PCT"]), xytext=(r["WY"], r["APR1_PCT"] + 4),
                     ha="center", fontsize=7.5, color="#fca5a5", fontweight="bold")
    ax1.set_ylabel("April 1 SWE (% of 1991-2020 Median)")
    ax1.set_xlabel("Water Year (Manual Snow Courses, 1950-2026)")
    ax1.set_title(f"Path A: 77-Year Extended Record (r = {r90:+.2f}, p = {p90:.3f}, R^2 = {r90**2*100:.1f}%)", fontsize=10.8, fontweight="bold")

    # Right: Box/Strip by ENSO phase across all 77 years
    grp_data = [lanina90["APR1_PCT"].values, neutral90["APR1_PCT"].values,
                snow90_wy[(snow90_wy["ONI_DJF"] >= 0.5) & (snow90_wy["ONI_PEAK_POS"] < 1.5)]["APR1_PCT"].values,
                strong90["APR1_PCT"].values]
    grp_lbls = [f"La Nina\n(n={len(grp_data[0])})", f"Neutral\n(n={len(grp_data[1])})",
                f"Weak/Mod EN\n(n={len(grp_data[2])})", f"Strong/Super EN\n(n={len(grp_data[3])})"]
    bp = ax2.boxplot(grp_data, labels=grp_lbls, patch_artist=True, widths=0.5,
                     medianprops={"color": "#ffffff", "lw": 2.0}, boxprops={"edgecolor": "#94a3b8"},
                     whiskerprops={"color": "#94a3b8"}, capprops={"color": "#94a3b8"})
    for patch, col in zip(bp["boxes"], ["#38bdf8", "#64748b", "#fbbf24", "#ef4444"]):
        patch.set_facecolor(col); patch.set_alpha(0.65)
    ax2.axhline(100, color="#cbd5e1", linestyle="--", lw=1.0)
    ax2.set_ylabel("April 1 SWE (% of Median)")
    ax2.set_title("77-Yr Distribution: Floor Rises, Median Unchanged", fontsize=10.8, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig5_90yr_snow_courses.png", dpi=160)
    plt.close(fig)

    # FIG 6: Multi-Index Signal vs Anti-Overfitting LOOCV Reality Check
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.2), gridspec_kw={"width_ratios": [1.15, 1.05]})
    style_dark_ax(ax1); style_dark_ax(ax2)
    idx_names = list(univariate["concurrent_djf"].keys())
    conc_r = [univariate["concurrent_djf"][k]["r"] for k in idx_names]
    y_pos = np.arange(len(idx_names))
    bcols = ["#22c55e" if abs(v) >= 0.29 else "#64748b" for v in conc_r]
    ax1.barh(y_pos, conc_r, color=bcols, height=0.6)
    ax1.axvline(0, color="#cbd5e1", lw=1.0)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([k.replace("_DJF", "") for k in idx_names], fontsize=9)
    ax1.set_xlim(-0.65, 0.65)
    ax1.set_xlabel("Pearson r with Triangle Peak SWE (1981-2026)")
    ax1.set_title("Path B: Concurrent Winter Teleconnection Correlations", fontsize=10.8, fontweight="bold")
    for yi, k in enumerate(idx_names):
        rv = univariate["concurrent_djf"][k]["r"]
        pv = univariate["concurrent_djf"][k]["p"]
        ax1.text(rv + (0.02 if rv >= 0 else -0.02), yi, f"{rv:+.2f} (p={pv:.2f})",
                 va="center", ha="left" if rv >= 0 else "right", fontsize=8, color="#f8fafc")

    # Right: In-Sample R^2 vs Strict LOOCV R^2 (Epistemic Overfitting Guard!)
    models = ["ONI Only\n(46 yr)", "Multi-Index\nAutumn Lead\n(Forecastable)", "Multi-Index\nConcurrent DJF\n(46 yr)", "Multi-Index\nConcurrent DJF\n(77 yr SnowCrs)"]
    in_r2 = [cv_oni["r2_in_sample_pct"], cv_lead["r2_in_sample_pct"], cv_conc["r2_in_sample_pct"], cv_conc90["r2_in_sample_pct"]]
    cv_r2 = [cv_oni["r2_loocv_pct"], cv_lead["r2_loocv_pct"], cv_conc["r2_loocv_pct"], cv_conc90["r2_loocv_pct"]]
    xp = np.arange(len(models))
    ax2.bar(xp - 0.18, in_r2, width=0.34, color="#38bdf8", alpha=0.85, label="In-Sample R^2 (%)")
    ax2.bar(xp + 0.18, cv_r2, width=0.34, color="#f97316", alpha=0.9, label="Out-of-Sample LOOCV R^2 (%)")
    ax2.axhline(0, color="#cbd5e1", lw=1.0)
    ax2.set_xticks(xp); ax2.set_xticklabels(models, fontsize=8.3)
    ax2.set_ylabel("Variance Explained (%)")
    ax2.set_title("Epistemic Guard: In-Sample vs Strict LOOCV Skill", fontsize=10.8, fontweight="bold")
    ax2.legend(loc="upper left", fontsize=8.5, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig6_multiindex_and_loocv.png", dpi=160)
    plt.close(fig)

    # FIG 7: Micro-Geography (Winter Park vs Vail vs Breck) + ERSSTv5 Cold-Tongue Gradient
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.1))
    style_dark_ax(ax1); style_dark_ax(ax2)
    rnames = ["Berthoud Summit\n(Winter Park)", "Vail Mountain\n(Vail)", "Copper Mountain\n(Copper)", "Hoosier Pass\n(Breckenridge)"]
    rkeys = ["Berthoud Summit", "Vail Mountain", "Copper Mountain", "Hoosier Pass"]
    en_spr = [microgeo[k]["strong_en_spring_gain_in"] for k in rkeys]
    ln_spr = [microgeo[k]["la_nina_spring_gain_in"] for k in rkeys]
    xp2 = np.arange(len(rkeys))
    ax1.bar(xp2 - 0.18, ln_spr, width=0.34, color="#38bdf8", alpha=0.85, label="La Nina Mar-Apr Gain")
    ax1.bar(xp2 + 0.18, en_spr, width=0.34, color="#ef4444", alpha=0.88, label="Strong/Super El Nino Mar-Apr Gain")
    ax1.set_xticks(xp2); ax1.set_xticklabels(rnames, fontsize=8.5)
    ax1.set_ylabel("Mean March-April SWE Gain (inches)")
    ax1.set_title("Path C: Spring Surge Inside the Triangle (Micro-Geography)", fontsize=10.5, fontweight="bold")
    ax1.legend(loc="upper right", fontsize=8.3, facecolor="#1e2433", edgecolor="#334155")

    # Right: ERSSTv5 Cold-Tongue Gradient Trend (1982-2026)
    ax2.plot(ct["WY"], ct["GRAD_N4_MINUS_N3"], color="#38bdf8", lw=1.8, marker="o", ms=3.5, label="West-minus-East (Nino4 - Nino3)")
    xs_ct = np.linspace(ct["WY"].min(), ct["WY"].max(), 50)
    ax2.plot(xs_ct, ic_3 + sl_3 * xs_ct, color="#fbbf24", linestyle="--", lw=1.8,
             label=f"Trend: {sl_3*10:+.2f} C/decade (p={p_3:.3f})")
    ax2.axhline(0, color="#64748b", linestyle=":", lw=1.0)
    ax2.set_xlabel("Water Year (1982-2026)")
    ax2.set_ylabel("DJF SST Anomaly Difference (Nino4 - Nino3, C)")
    ax2.set_title("Path D: Equatorial Pacific Zonal Gradient ('Cold Tongue' Puzzle)", fontsize=10.3, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8.3, facecolor="#1e2433", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig7_microgeo_and_coldtongue.png", dpi=160)
    plt.close(fig)

    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "path_a_90yr_snow_courses": {
            "courses_loaded": courses_loaded,
            "wy_range_with_oni": [int(snow90_wy["WY"].min()), int(snow90_wy["WY"].max())],
            "n_winters": int(len(snow90_wy)),
            "pearson_r_oni_apr1": round(float(r90), 3),
            "pearson_p": round(float(p90), 4),
            "r2_pct": round(float(r90**2 * 100.0), 2),
            "strong_super_en_n": int(len(strong90)),
            "strong_super_en_mean_pct": round(float(strong90["APR1_PCT"].mean()), 2),
            "strong_super_en_median_pct": round(float(strong90["APR1_PCT"].median()), 2),
            "strong_super_en_min_pct": round(float(strong90["APR1_PCT"].min()), 2),
            "strong_super_en_max_pct": round(float(strong90["APR1_PCT"].max()), 2),
            "strong_super_en_events": strong90[["WY", "ONI_DJF", "ONI_PEAK_POS", "APR1_PCT"]].round(2).to_dict(orient="records"),
            "la_nina_mean_pct": round(float(lanina90["APR1_PCT"].mean()), 2),
            "neutral_mean_pct": round(float(neutral90["APR1_PCT"].mean()), 2),
        },
        "path_b_multiindex_and_loocv": {
            "latest_autumn_2026_indices": latest_ond,
            "univariate_correlations": univariate,
            "spring_gain_correlations": spring_corrs,
            "loocv_models": {
                "oni_only_46yr": cv_oni,
                "multiindex_autumn_lead_46yr": cv_lead,
                "multiindex_concurrent_djf_46yr": cv_conc,
                "multiindex_concurrent_djf_77yr": cv_conc90,
            },
        },
        "path_c_microgeography": microgeo,
        "path_d_cold_tongue_gradient": {
            "wy_range": [int(ct["WY"].min()), int(ct["WY"].max())],
            "nino4_minus_nino3_trend_c_per_decade": round(float(sl_3 * 10.0), 3),
            "nino4_minus_nino3_p": round(float(p_3), 4),
            "nino4_minus_nino12_trend_c_per_decade": round(float(sl_12 * 10.0), 3),
            "nino4_minus_nino12_p": round(float(p_12), 4),
        },
    }
    (OUT_DIR / "phase2_results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"DONE Phase 2 in {results['elapsed_s']}s. Wrote phase2_results.json + 3 PNGs.", flush=True)


if __name__ == "__main__":
    main()
