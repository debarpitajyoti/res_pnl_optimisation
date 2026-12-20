"""Step 3: ads, inferred rather than scraped.

1. Spot likely ad pushes: runs of days where a restaurant's slice is well above
   what rating, offers, momentum and the pie explain (the share model's leftover).
2. Measure how big those jumps typically are, per competitor group.
3. If owners told us when they ran ads and roughly what they spent, use those
   days to learn "extra orders per rupee". Otherwise use the industry prior.
4. Response curve: extra orders = ceiling x (1 - e^(-spend x orders_per_rupee / ceiling)).
   Early rupees work best, then the good ad slots fill up.
"""

import numpy as np
import pandas as pd

from . import config


def detect_bursts(panel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for unit, d in panel.dropna(subset=["residual"]).groupby("unit"):
        r = d["residual"].to_numpy()
        if len(r) < 14:
            continue
        base = np.median(r)
        sd = r.std() or 1e-9
        flag = (r - base) / sd > config.BURST_Z
        dates = d["date"].to_numpy()
        i = 0
        while i < len(flag):
            if flag[i]:
                j = i
                while j + 1 < len(flag) and flag[j + 1]:
                    j += 1
                if j - i + 1 >= config.BURST_MIN_DAYS:
                    lift = float(np.mean(np.exp(r[i:j + 1] - base)) - 1)
                    rows.append({
                        "unit": unit,
                        "restaurant_id": d["restaurant_id"].iloc[0],
                        "restaurant_name": d["restaurant_name"].iloc[0],
                        "platform": d["platform"].iloc[0],
                        "cohort": d["cohort"].iloc[0],
                        "start": pd.Timestamp(dates[i]).date().isoformat(),
                        "end": pd.Timestamp(dates[j]).date().isoformat(),
                        "days": int(j - i + 1),
                        "lift": round(lift, 3),
                    })
                i = j + 1
            else:
                i += 1
    return pd.DataFrame(rows, columns=["unit", "restaurant_id", "restaurant_name", "platform",
                                       "cohort", "start", "end", "days", "lift"])


def typical_lift(bursts: pd.DataFrame) -> dict:
    """Median jump size per competitor group, with an overall fallback."""
    out = {}
    if bursts.empty:
        return out
    for cohort, b in bursts.groupby("cohort"):
        out[cohort] = float(b["lift"].median())
    out["_all"] = float(bursts["lift"].median())
    return out


def calibrate_from_ads_log(panel: pd.DataFrame, ads: pd.DataFrame) -> dict:
    """Orders per rupee per platform, from owner-reported ad days."""
    if ads is None or ads.empty:
        return {}
    a = ads[ads["ad_spend"] > 0]
    if a.empty:
        return {}
    m = panel.merge(a, on=["date", "platform", "restaurant_id"], how="inner")
    m = m.dropna(subset=["residual"])
    if m.empty:
        return {}
    base = panel.dropna(subset=["residual"]).groupby("unit")["residual"].median()
    m["excess"] = (m["residual"] - m["unit"].map(base)).clip(lower=0)
    m["extra_orders"] = m["orders_likely"] * (1 - np.exp(-m["excess"]))
    out = {}
    for platform, g in m.groupby("platform"):
        spend = g["ad_spend"].sum()
        if len(g) >= 3 and spend > 0:
            out[platform] = {"orders_per_rupee": float(g["extra_orders"].sum() / spend),
                             "ad_days": int(len(g)), "spend": float(spend)}
    return out


def orders_per_rupee(platform: str, calib: dict) -> dict:
    p = config.ADS_PRIOR
    prior = {lvl: p["click_to_order"][lvl] * p["incremental_share"][lvl] / p["cpc"][lvl]
             for lvl in ["low", "likely", "high"]}
    if platform in calib and calib[platform]["orders_per_rupee"] > 0:
        emp = calib[platform]["orders_per_rupee"]
        # Blend: trust the owners' data more as ad days accumulate
        w = min(calib[platform]["ad_days"] / 30.0, 0.8)
        likely = w * emp + (1 - w) * prior["likely"]
        return {"low": likely * 0.6, "likely": likely, "high": likely * 1.4, "source": "owner ad log + prior"}
    return {**prior, "source": "industry prior"}


def max_lift(cohort: str, lifts: dict) -> dict:
    t = lifts.get(cohort, lifts.get("_all"))
    if t is None or not np.isfinite(t) or t <= 0:
        return {**{k: v for k, v in config.ADS_PRIOR["max_lift"].items()}, "source": "prior"}
    # Detected jumps are picked for being unusually high, so they overstate a
    # typical push; cap the ceiling at 80% of baseline orders.
    likely = float(np.clip(t, 0.10, 0.80))
    return {"low": likely * 0.6, "likely": likely, "high": likely * 1.4, "source": "detected jumps"}


def curve(baseline_orders: dict, opr: dict, lift: dict, max_spend: float, step: float = 10.0):
    spend = np.arange(0, max_spend + step, step)
    out = {"spend": spend}
    for lvl in ["low", "likely", "high"]:
        cap = max(lift[lvl] * baseline_orders[lvl], 1e-6)
        out[lvl] = cap * (1 - np.exp(-spend * opr[lvl] / cap))
    return out
