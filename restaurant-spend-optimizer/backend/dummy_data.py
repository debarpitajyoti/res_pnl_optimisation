"""Simulated scrape data, standing in until real scraper output is plugged in.

It simulates what the apps do (as we model it) so the algorithm can be checked:
a daily pie per area x cuisine x platform, restaurants winning slices by rating,
delivery time, offers, hidden ad pushes and momentum, and a fraction of orders
leaving ratings. Only what a scraper could see is written to scrape.csv. True
orders are returned separately for testing and never used by the model.

Run:  python -m backend.dummy_data   (writes data/sample/*.csv)
"""

from pathlib import Path

import numpy as np
import pandas as pd

LOCALITIES = ["Koramangala", "Indiranagar"]
CUISINES = ["North Indian", "Biryani"]
PLATFORMS = ["swiggy", "zomato"]
NAMES = ["Tandoor", "Dhaba", "Kitchen", "House", "Point", "Corner", "Express", "Junction",
         "Darbar", "Bowl", "Spice", "Zaika", "Rasoi", "Grill", "Handi"]
PREFIX = ["Royal", "Punjabi", "Delhi", "Spicy", "Urban", "Desi", "Shahi", "Classic", "Hyderabadi",
          "Lucknowi", "Paradise", "Nawab", "Golden", "Kolkata", "Bombay"]

TRUE = {"rating": 1.2, "pull": 1.6, "eta": -0.025, "momentum": 0.3, "ad_max": 0.5, "ad_half": 800.0,
        "rating_rate": {"swiggy": 0.08, "zomato": 0.07}}


def _pull(depth):
    return 1 - np.exp(-depth / 0.20)


def _offer(rng):
    if rng.random() < 0.6:
        return ("percent", float(rng.choice([20, 30, 40, 50])), float(rng.choice([75, 100, 120])),
                float(rng.choice([149, 199, 0])))
    if rng.random() < 0.85:
        return ("flat", float(rng.choice([50, 75, 100])), 0.0, float(rng.choice([249, 299, 349])))
    return ("bogo", 0.0, 0.0, 0.0)


def _rupees_off(t, v, cap, mo, aov):
    if t == "percent":
        off = v / 100 * aov
        off = min(off, cap) if cap else off
    elif t == "flat":
        off = v
    elif t == "bogo":
        off = 0.35 * aov
    else:
        return 0.0
    if mo and aov < mo:
        off *= 0.5
    return min(off, 0.5 * aov)


def generate(seed: int = 7, days: int = 90, per_group: int = 10, clients_total: int = 10):
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2026-09-01")
    dates = [start + pd.Timedelta(days=i) for i in range(days)]

    # Restaurants (shared across platforms)
    rests = []
    groups = [(l, c) for l in LOCALITIES for c in CUISINES]
    k = 0
    for gi, (loc, cui) in enumerate(groups):
        for j in range(per_group):
            k += 1
            rests.append({
                "restaurant_id": f"R{k:03d}",
                "restaurant_name": f"{PREFIX[(k * 7) % len(PREFIX)]} {NAMES[(k * 3) % len(NAMES)]}",
                "locality": loc, "cuisine": cui, "is_client": 0,
                "appeal": rng.normal(0, 0.5), "rating": rng.uniform(3.6, 4.6),
                "eta": rng.uniform(25, 45), "aov": float(rng.integers(250, 551)),
                "rc0": int(rng.integers(300, 8000)),
            })
    # Spread clients across groups: 3, 3, 2, 2
    per = [3, 3, 2, 2]
    for gi, n in enumerate(per):
        idx = [gi * per_group + j for j in range(n)]
        for i in idx[: max(0, min(n, clients_total))]:
            rests[i]["is_client"] = 1

    rows, ad_rows, truth = [], [], []
    for plat in PLATFORMS:
        rr = TRUE["rating_rate"][plat]
        for gi, (loc, cui) in enumerate(groups):
            members = [r for r in rests if r["locality"] == loc and r["cuisine"] == cui]
            n = len(members)
            base_pie = rng.uniform(250, 500)
            appeal = np.array([m["appeal"] + rng.normal(0, 0.15) for m in members])
            rating = np.array([m["rating"] for m in members])
            eta = np.array([m["eta"] + rng.normal(0, 2) for m in members])
            aov = np.array([m["aov"] for m in members])
            rc = np.array([m["rc0"] * rng.uniform(0.6, 1.2) for m in members])
            offer = [("none", 0.0, 0.0, 0.0) if rng.random() < 0.5 else _offer(rng) for _ in members]
            ad_left = np.zeros(n, dtype=int)
            ad_spend = np.zeros(n)
            hist = []  # log share history for momentum
            for t, day in enumerate(dates):
                # Offers switch on and off now and then
                for i in range(n):
                    if rng.random() < 0.03:
                        offer[i] = ("none", 0.0, 0.0, 0.0) if offer[i][0] != "none" else _offer(rng)
                # Hidden ad pushes
                for i in range(n):
                    if ad_left[i] == 0 and rng.random() < 0.02:
                        ad_left[i] = int(rng.integers(5, 11))
                        ad_spend[i] = float(rng.integers(300, 1500))
                spend_today = np.where(ad_left > 0, ad_spend, 0.0)
                ad_boost = TRUE["ad_max"] * (1 - np.exp(-spend_today / TRUE["ad_half"]))

                off = np.array([_rupees_off(*offer[i], aov[i]) for i in range(n)])
                depth = off / aov
                mom = 0.0
                if len(hist) >= 7:
                    ls = hist[-7]
                    mom = TRUE["momentum"] * (ls - ls.mean())
                u = (appeal + TRUE["rating"] * (rating - 4.0) + TRUE["pull"] * _pull(depth)
                     + TRUE["eta"] * (eta - 35) + ad_boost + mom)
                share = np.exp(u - u.max())
                share /= share.sum()
                wk = 1.25 if day.dayofweek >= 4 else 1.0
                rain = 1.3 if rng.random() < 0.1 else 1.0
                pie = base_pie * wk * rain * rng.lognormal(0, 0.05)
                orders = rng.poisson(pie * share)
                new_r = rng.binomial(orders, rr)
                rc = rc + new_r
                rating = np.clip(rating + rng.normal(0, 0.004, n), 3.0, 4.9)
                hist.append(np.log(np.maximum(orders, 0.5) / max(orders.sum(), 1)))

                for i, m in enumerate(members):
                    t_, v, cap, mo = offer[i]
                    rows.append({
                        "date": day.date().isoformat(), "platform": plat,
                        "restaurant_id": m["restaurant_id"], "restaurant_name": m["restaurant_name"],
                        "locality": loc, "cuisine": cui, "is_client": m["is_client"],
                        "rating": round(float(rating[i]), 1), "rating_count": int(rc[i]),
                        "offer_type": t_, "offer_value": v, "offer_cap": cap, "min_order": mo,
                        "aov_estimate": aov[i], "delivery_time_min": int(round(eta[i])),
                    })
                    truth.append({"date": day.date().isoformat(), "platform": plat,
                                  "restaurant_id": m["restaurant_id"], "true_orders": int(orders[i]),
                                  "true_ad_spend": float(spend_today[i])})
                    if m["is_client"] and spend_today[i] > 0:
                        # Owners remember roughly, not exactly
                        ad_rows.append({"date": day.date().isoformat(), "platform": plat,
                                        "restaurant_id": m["restaurant_id"],
                                        "ad_spend": float(round(spend_today[i] * rng.uniform(0.8, 1.2), -1))})
                ad_left = np.maximum(ad_left - 1, 0)

    return pd.DataFrame(rows), pd.DataFrame(ad_rows, columns=["date", "platform", "restaurant_id", "ad_spend"]), pd.DataFrame(truth)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data" / "sample"
    out.mkdir(parents=True, exist_ok=True)
    scrape, ads, truth = generate()
    scrape.to_csv(out / "scrape.csv", index=False)
    ads.to_csv(out / "ads_log.csv", index=False)
    print(f"Wrote {len(scrape)} scrape rows and {len(ads)} ad-log rows to {out}")
