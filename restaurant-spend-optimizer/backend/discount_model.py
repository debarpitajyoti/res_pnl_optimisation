"""Step 4: discounts.

For a restaurant on one platform we try real offer levels (Rs 20 off and up, in
Rs 10 steps, never above half the order value) and ask the share model what
each does to its slice:

  appeal change = b_discount x (pull(new offer) - pull(current offer))
  new orders    = baseline orders x new slice / current slice
  daily cost    = rupees off x redemption x new orders
                  (paid on ALL orders, including ones that would have come anyway)

Each level is a discrete choice: an offer can't be "Rs 3 off". The allocator
picks at most one level per platform.
"""

import numpy as np

from . import config
from .pipeline import discount_pull
from .share_model import new_share


def levels(state: dict, beta: float, beta_se: float):
    """All offer levels above today's, with extra daily cost and extra orders."""
    aov = state["aov"]
    r0 = state["rupees_off"]
    d0 = r0 / aov
    lo = max(config.MIN_OFFER_RUPEES, r0 + config.OFFER_STEP_RUPEES)
    lo = np.ceil(lo / config.OFFER_STEP_RUPEES) * config.OFFER_STEP_RUPEES
    grid = np.arange(lo, aov * config.MAX_DISCOUNT_DEPTH + 1e-9, config.OFFER_STEP_RUPEES)
    betas = {"low": max(beta - 1.28 * beta_se, 0.0), "likely": max(beta, 0.0),
             "high": max(beta + 1.28 * beta_se, 0.0)}
    out = []
    for r in grid:
        row = {"rupees_off": float(r), "pct_of_order": float(round(100 * r / aov, 1))}
        for lvl, b in betas.items():
            du = b * (discount_pull(r / aov) - discount_pull(d0))
            s1 = float(new_share(state["share"], state["n_in_group"], du))
            base = state[f"orders_{lvl}"]
            orders = base * s1 / max(state["share"], 1e-6)
            row[lvl] = orders - base
            if lvl == "likely":
                # Cost judged on the likely case; it is the same offer in every case
                row["cost"] = r * config.REDEMPTION_RATE * orders - r0 * config.REDEMPTION_RATE * base
        out.append(row)
    return out
