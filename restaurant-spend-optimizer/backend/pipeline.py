"""Step 1: turn the daily scrape into an order pulse, competitor groups and shares.

Output is one row per restaurant, platform and day with:
  depth      - rupees off a typical order / order value (0 = no offer)
  pulse      - 7-day average of new ratings per day (the order pulse)
  orders_*   - pulse / assumed rating share (low, likely, high)
  pie        - sum of pulse across the competitor group that day
  share      - this restaurant's slice of the pie
"""

import numpy as np
import pandas as pd

from . import config


def rupees_off(offer_type, value, cap, min_order, aov):
    """Expected rupees off a typical order for one offer."""
    if offer_type == "percent":
        off = value / 100.0 * aov
        if cap and cap > 0:
            off = min(off, cap)
    elif offer_type == "flat":
        off = value
    elif offer_type == "bogo":
        off = config.BOGO_EQUIVALENT * aov
    else:
        return 0.0
    # A typical order below the minimum only qualifies if the customer tops up,
    # so count it as half.
    if min_order and aov < min_order:
        off *= 0.5
    return float(min(off, aov * config.MAX_DISCOUNT_DEPTH))


def discount_pull(depth):
    """How strongly a discount pulls customers. Rises with depth but flattens:
    the first 10% off matters much more than going from 40% to 50%."""
    return 1.0 - np.exp(-np.asarray(depth, dtype=float) / config.DISCOUNT_SATURATION)


def build_panel(scrape: pd.DataFrame) -> pd.DataFrame:
    df = scrape.copy()
    df["unit"] = df["restaurant_id"] + "|" + df["platform"]
    df["cohort"] = df["platform"] + "|" + df["locality"] + "|" + df["cuisine"]

    df["rupees_off"] = [
        rupees_off(t, v, c, m, a)
        for t, v, c, m, a in zip(df["offer_type"], df["offer_value"], df["offer_cap"],
                                 df["min_order"], df["aov_estimate"])
    ]
    df["depth"] = df["rupees_off"] / df["aov_estimate"]
    df["pull"] = discount_pull(df["depth"])

    df = df.sort_values(["unit", "date"])
    g = df.groupby("unit", sort=False)
    df["new_ratings"] = g["rating_count"].diff().clip(lower=0)
    df["pulse"] = g["new_ratings"].transform(
        lambda s: s.rolling(config.ROLLING_DAYS, min_periods=3).mean())
    df = df.dropna(subset=["pulse"]).copy()

    for level in ["low", "likely", "high"]:
        # Fewer orders when we assume more people rate (rate "high" -> orders "low").
        flip = {"low": "high", "likely": "likely", "high": "low"}[level]
        rate = df["platform"].map(lambda p: config.RATING_RATE.get(p, config.RATING_RATE["swiggy"])[flip])
        df[f"orders_{level}"] = df["pulse"] / rate

    df["pie"] = df.groupby(["cohort", "date"])["pulse"].transform("sum")
    df["n_in_group"] = df.groupby(["cohort", "date"])["pulse"].transform("size")
    df["share"] = np.where(df["pie"] > 0, df["pulse"] / df["pie"], np.nan)

    # Features relative to the competitor group that day (Step 2: "compared with the others")
    eps = 1e-4
    df["log_share"] = np.log(df["share"].clip(lower=eps))
    grp = df.groupby(["cohort", "date"])
    df["y_rel"] = df["log_share"] - grp["log_share"].transform("mean")
    df["pull_rel"] = df["pull"] - grp["pull"].transform("mean")
    df["rating_rel"] = df["rating"] - grp["rating"].transform("mean")
    df["log_rc"] = np.log1p(df["rating_count"])
    df["log_rc_rel"] = df["log_rc"] - grp["log_rc"].transform("mean")
    df["eta_rel"] = df["delivery_time_min"] - grp["delivery_time_min"].transform("mean")
    df["momentum"] = df.groupby("unit")["y_rel"].shift(config.MOMENTUM_LAG_DAYS)
    return df.reset_index(drop=True)
