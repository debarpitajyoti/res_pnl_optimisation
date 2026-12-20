"""Runs the five steps on whatever data is loaded and answers the website's questions."""

import io

import numpy as np
import pandas as pd

from . import ads_model, allocator, config, discount_model, pipeline, share_model
from .schema import validate_ads, validate_scrape


def _r(x, n=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), n)


class Engine:
    def __init__(self):
        self.scrape = None
        self.ads = None
        self.panel = None
        self.fit = None
        self.bursts = None
        self.lifts = {}
        self.calib = {}
        self.source = None

    # ---------- loading ----------
    def load(self, scrape_df: pd.DataFrame, ads_df: pd.DataFrame | None = None, source: str = "upload"):
        scrape = validate_scrape(scrape_df)
        ads = validate_ads(ads_df)
        panel = pipeline.build_panel(scrape)
        if panel.empty:
            raise ValueError("Not enough days of data: need at least 4 days per restaurant.")
        fit, panel = share_model.fit(panel)
        bursts = ads_model.detect_bursts(panel)
        self.scrape, self.ads, self.panel, self.fit = scrape, ads, panel, fit
        self.bursts = bursts
        self.lifts = ads_model.typical_lift(bursts)
        self.calib = ads_model.calibrate_from_ads_log(panel, ads)
        self.source = source
        return self.summary()

    def load_csv_text(self, scrape_csv: str, ads_csv: str | None, source="upload"):
        scrape = pd.read_csv(io.StringIO(scrape_csv))
        ads = pd.read_csv(io.StringIO(ads_csv)) if ads_csv and ads_csv.strip() else None
        return self.load(scrape, ads, source)

    # ---------- reads ----------
    def require(self):
        if self.panel is None:
            raise ValueError("No data loaded yet.")

    def summary(self):
        self.require()
        s = self.scrape
        return {
            "source": self.source,
            "rows": int(len(s)),
            "restaurants": int(s["restaurant_id"].nunique()),
            "clients": int(s.loc[s["is_client"] == 1, "restaurant_id"].nunique()),
            "platforms": sorted(s["platform"].unique().tolist()),
            "groups": int(self.panel["cohort"].nunique()),
            "date_from": s["date"].min().date().isoformat(),
            "date_to": s["date"].max().date().isoformat(),
            "ad_log_rows": int(len(self.ads)),
            "likely_ad_pushes": int(len(self.bursts)),
        }

    def restaurants(self):
        self.require()
        s = self.scrape.sort_values("date").groupby("restaurant_id").last().reset_index()
        plats = self.scrape.groupby("restaurant_id")["platform"].unique()
        return [{"restaurant_id": r.restaurant_id, "name": r.restaurant_name, "locality": r.locality,
                 "cuisine": r.cuisine, "is_client": bool(r.is_client),
                 "platforms": sorted(plats[r.restaurant_id].tolist())}
                for r in s.itertuples()]

    def model_info(self):
        self.require()
        f = self.fit
        return {
            "factors": f.as_rows(),
            "rows_used": f.n_rows,
            "fit_r2": _r(f.r2, 3),
            "likely_ad_pushes": self.bursts.sort_values("start").to_dict("records"),
            "typical_ad_lift": {k: _r(v, 3) for k, v in self.lifts.items()},
            "ad_calibration": self.calib,
            "assumptions": {
                "rating_rate": config.RATING_RATE,
                "commission": config.COMMISSION,
                "ads_prior": config.ADS_PRIOR,
                "redemption_rate": config.REDEMPTION_RATE,
            },
        }

    def timeline(self, restaurant_id: str, platform: str):
        self.require()
        unit = f"{restaurant_id}|{platform}"
        d = self.panel[self.panel["unit"] == unit].sort_values("date")
        if d.empty:
            raise ValueError("No data for that restaurant and platform.")
        cohort = d["cohort"].iloc[0]
        g = self.panel[self.panel["cohort"] == cohort]
        rivals = (g.groupby(["restaurant_id", "restaurant_name"])
                  .agg(share=("share", "mean"), depth=("depth", "mean"), rating=("rating", "last"))
                  .reset_index().sort_values("share", ascending=False))
        ads = self.ads[(self.ads["restaurant_id"] == restaurant_id) & (self.ads["platform"] == platform)]
        return {
            "cohort": cohort,
            "dates": d["date"].dt.date.astype(str).tolist(),
            "orders_likely": [_r(x, 1) for x in d["orders_likely"]],
            "orders_low": [_r(x, 1) for x in d["orders_low"]],
            "orders_high": [_r(x, 1) for x in d["orders_high"]],
            "share": [_r(x, 4) for x in d["share"]],
            "pie": [_r(x, 2) for x in d["pie"]],
            "rupees_off": [_r(x, 0) for x in d["rupees_off"]],
            "rating": [_r(x, 2) for x in d["rating"]],
            "residual": [_r(x, 3) for x in d["residual"]],
            "bursts": self.bursts[self.bursts["unit"] == unit].to_dict("records"),
            "ad_log": [{"date": a.date.date().isoformat(), "spend": float(a.ad_spend)} for a in ads.itertuples()],
            "rivals": [{"restaurant_id": r.restaurant_id, "name": r.restaurant_name,
                        "share": _r(r.share, 4), "avg_depth": _r(r.depth, 3), "rating": _r(r.rating, 1),
                        "is_self": r.restaurant_id == restaurant_id} for r in rivals.itertuples()],
        }

    # ---------- planning ----------
    def _unit_state(self, unit):
        d = self.panel[self.panel["unit"] == unit].sort_values("date").tail(7)
        last = d.iloc[-1]
        return {
            "unit": unit, "platform": last["platform"], "cohort": last["cohort"],
            "aov": float(last["aov_estimate"]), "rupees_off": float(last["rupees_off"]),
            "share": float(d["share"].mean()), "n_in_group": int(last["n_in_group"]),
            **{f"orders_{l}": float(d[f"orders_{l}"].mean()) for l in ["low", "likely", "high"]},
        }

    def plan(self, restaurant_id: str, budget: float, mode: str = "likely",
             max_cost_per_order: float | None = None, platforms: list[str] | None = None):
        self.require()
        mode = "low" if mode in ("low", "careful") else "likely"
        units = self.panel.loc[self.panel["restaurant_id"] == restaurant_id, "unit"].unique()
        if len(units) == 0:
            raise ValueError("Unknown restaurant.")
        states = [self._unit_state(u) for u in units]
        if platforms:
            states = [s for s in states if s["platform"] in platforms]
        aov = float(np.mean([s["aov"] for s in states]))
        if not max_cost_per_order:
            max_cost_per_order = round(aov * config.DEFAULT_MAX_COST_SHARE_OF_AOV)

        beta = self.fit.coef["pull_rel"]
        beta_se = self.fit.se["pull_rel"]
        ads_opts, disc_opts, current = [], [], []
        for s in states:
            p = s["platform"]
            # Ads: any amount, diminishing returns
            opr = ads_model.orders_per_rupee(p, self.calib)
            lift = ads_model.max_lift(s["cohort"], self.lifts)
            base = {l: s[f"orders_{l}"] for l in ["low", "likely", "high"]}
            ac = ads_model.curve(base, opr, lift, max_spend=max(budget, 10))
            ads_opts.append({"key": f"ads|{p}", "label": f"{p.title()} ads", "platform": p,
                             "spend": ac["spend"], "low": ac["low"], "likely": ac["likely"], "high": ac["high"],
                             "source": f"orders per rupee from {opr['source']}; ceiling from {lift['source']}"})
            # Discounts: real offer levels only
            disc_opts.append({"key": f"discount|{p}", "label": f"{p.title()} discount", "platform": p,
                              "current_rupees_off": s["rupees_off"],
                              "levels": discount_model.levels(s, beta, beta_se),
                              "source": "share model, learned from competitors' offer changes"})
            current.append(self._current_offer_check(s, beta))

        result = allocator.allocate(ads_opts, disc_opts, budget, max_cost_per_order, mode)
        # Money view (CM2 lens): extra revenue after commission vs marketing spend
        for line in result["lines"]:
            p = line["platform"]
            st = next(s for s in states if s["platform"] == p)
            rev = line["extra_orders"]["likely"] * st["aov"]
            net = rev * (1 - config.COMMISSION.get(p, 0.3))
            line["extra_revenue"] = round(rev)
            line["extra_revenue_after_commission"] = round(net)
            line["after_commission_minus_spend"] = round(net - line["spend"])
        result.update({
            "restaurant_id": restaurant_id,
            "budget": budget, "mode": "careful" if mode == "low" else "bold",
            "max_cost_per_order": max_cost_per_order,
            "aov": round(aov),
            "baseline_orders_per_day": {l: round(sum(s[f"orders_{l}"] for s in states), 1) for l in ["low", "likely", "high"]},
            "current_offers": current,
            "ads_curves": [{"key": o["key"], "label": o["label"], "spend": o["spend"].tolist(),
                            "likely": np.round(o["likely"], 3).tolist(), "low": np.round(o["low"], 3).tolist(),
                            "high": np.round(o["high"], 3).tolist(), "source": o["source"]} for o in ads_opts],
            "discount_levels": [{"key": d["key"], "label": d["label"], "source": d["source"],
                                 "current_rupees_off": round(d["current_rupees_off"]),
                                 "levels": [{"rupees_off": lv["rupees_off"], "pct_of_order": lv["pct_of_order"],
                                             "daily_cost": round(lv["cost"]), "extra_orders": round(lv["likely"], 2),
                                             "cost_per_extra_order": round(lv["cost"] / lv["likely"], 1) if lv["likely"] > 0 else None}
                                            for lv in d["levels"]]} for d in disc_opts],
        })
        return result

    def _current_offer_check(self, s, beta):
        """Is today's offer earning its cost? Compare with no offer."""
        r0 = s["rupees_off"]
        out = {"platform": s["platform"], "current_rupees_off": round(r0)}
        if r0 <= 0:
            out["note"] = "No offer running."
            return out
        du = beta * (pipeline.discount_pull(0.0) - pipeline.discount_pull(r0 / s["aov"]))
        s_none = share_model.new_share(s["share"], s["n_in_group"], du)
        base = s["orders_likely"]
        without = base * s_none / s["share"]
        extra = base - without
        cost = r0 * config.REDEMPTION_RATE * base
        out.update({"daily_cost": round(cost), "orders_it_adds": float(round(float(extra), 1)),
                    "cost_per_extra_order": float(round(cost / extra, 1)) if extra > 0 else None})
        return out


ENGINE = Engine()
