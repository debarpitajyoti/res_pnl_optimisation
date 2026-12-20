"""Step 5: decide where the budget goes.

Ads can take any amount, so they're filled Rs 10 at a time: each coin goes to
the platform whose next Rs 10 buys the most extra orders. Discounts come in real
offer levels (Rs 20 off, Rs 30 off, ...), so for each platform we try every
level, including "no change", and fill the leftover with ad coins.

We keep the combination that buys the most extra orders where every rupee stays
under the owner's limit per extra order. Money that can't clear that bar is
reported as "keep it".
"""

import itertools

import numpy as np

from . import config


def _fill_ads(ads_opts, budget, limit, mode):
    coin = config.COIN
    alloc = {o["key"]: 0.0 for o in ads_opts}
    remaining = budget
    reason = "budget used"

    def gain(o, x):
        return float(np.interp(x + coin, o["spend"], o[mode], right=o[mode][-1])
                     - np.interp(x, o["spend"], o[mode]))

    while remaining >= coin - 1e-9:
        best, best_gain = None, 0.0
        for o in ads_opts:
            g = gain(o, alloc[o["key"]])
            if g > best_gain:
                best, best_gain = o, g
        if best is None or best_gain <= 1e-9:
            reason = "no option adds more orders"
            break
        if coin / best_gain > limit:
            reason = "the next rupee would cost more than your limit per extra order"
            break
        alloc[best["key"]] += coin
        remaining -= coin
    return alloc, reason


def allocate(ads_opts: list[dict], disc_opts: list[dict], budget: float, limit: float, mode: str = "likely"):
    """ads_opts: [{key, label, platform, spend[], low[], likely[], high[]}]
    disc_opts: [{key, label, platform, levels: [{rupees_off, pct_of_order, cost, low, likely, high}], current_rupees_off}]
    mode: 'likely' (bold) or 'low' (careful)."""
    choices_per_platform = []
    for d in disc_opts:
        ok = [None] + [lv for lv in d["levels"]
                       if lv["cost"] <= budget and lv[mode] > 0 and lv["cost"] / lv[mode] <= limit]
        choices_per_platform.append(ok)

    best = None
    for combo in itertools.product(*choices_per_platform) if choices_per_platform else [()]:
        dcost = sum(c["cost"] for c in combo if c)
        if dcost > budget + 1e-9:
            continue
        alloc, reason = _fill_ads(ads_opts, budget - dcost, limit, mode)
        extra = sum(c[mode] for c in combo if c) + sum(
            float(np.interp(alloc[o["key"]], o["spend"], o[mode])) for o in ads_opts)
        spent = dcost + sum(alloc.values())
        score = (round(extra, 6), -spent)
        if best is None or score > best[0]:
            best = (score, combo, alloc, reason, spent)

    _, combo, alloc, reason, spent = best
    lines, tot = [], {"low": 0.0, "likely": 0.0, "high": 0.0}
    for o in ads_opts:
        x = alloc[o["key"]]
        ex = {l: float(np.interp(x, o["spend"], o[l])) for l in tot}
        lines.append({"key": o["key"], "label": o["label"], "platform": o["platform"], "lever": "ads",
                      "spend": round(x, 2), "extra_orders": ex})
    for d, c in zip(disc_opts, combo):
        if c:
            ex = {l: float(c[l]) for l in tot}
            detail = {"current_rupees_off": round(d["current_rupees_off"]), "suggested_rupees_off": round(c["rupees_off"]),
                      "suggested_pct_of_order": c["pct_of_order"]}
            spend = c["cost"]
        else:
            ex = {l: 0.0 for l in tot}
            detail = {"current_rupees_off": round(d["current_rupees_off"]), "suggested_rupees_off": round(d["current_rupees_off"]),
                      "suggested_pct_of_order": None}
            spend = 0.0
        lines.append({"key": d["key"], "label": d["label"], "platform": d["platform"], "lever": "discount",
                      "spend": round(spend, 2), "extra_orders": ex, "detail": detail})
    for ln in lines:
        for l in tot:
            tot[l] += ln["extra_orders"][l]
        ln["cost_per_extra_order"] = (round(ln["spend"] / ln["extra_orders"]["likely"], 1)
                                      if ln["spend"] > 0 and ln["extra_orders"]["likely"] > 0 else None)
        ln["extra_orders"] = {k: round(v, 2) for k, v in ln["extra_orders"].items()}
    kept = round(budget - spent, 2)
    if kept >= config.COIN and reason == "budget used":
        reason = "a cheaper offer level or ad amount couldn't use the rest"
    return {
        "lines": lines, "spent": round(spent, 2), "kept": kept, "stop_reason": reason if kept > 0 else "budget used",
        "extra_orders": {k: round(v, 2) for k, v in tot.items()},
        "cost_per_extra_order": round(spent / tot["likely"], 1) if spent > 0 and tot["likely"] > 0 else None,
    }
