"""Step 2: the ranking, modelled as each restaurant's slice of its group's pie.

We fit, across all restaurants and days:

  relative slice = restaurant's own baseline appeal
                 + b_discount  * discount pull vs competitors
                 + b_rating    * rating vs competitors
                 + b_delivery  * delivery time vs competitors
                 + b_momentum  * its relative slice a week ago
                 + leftover (unexplained; Step 3 reads ads from this)

"Baseline appeal" is handled by comparing each restaurant only with itself over
time, so a famous brand doesn't get mistaken for a good offer. The discount
effect is learned mostly from competitors switching offers on and off.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# Number of ratings is left out on purpose: it grows *because of* orders, so it
# would explain orders with orders.
FEATURES = ["pull_rel", "rating_rel", "eta_rel", "momentum"]
LABELS = {
    "pull_rel": "Discount vs competitors",
    "rating_rel": "Rating vs competitors",
    "eta_rel": "Delivery time vs competitors (per minute)",
    "momentum": "Momentum (last week's slice)",
}
# Fallbacks when the data can't support an estimate yet
PRIOR = {"pull_rel": 1.0, "rating_rel": 0.8, "eta_rel": -0.02, "momentum": 0.3}


@dataclass
class ShareFit:
    coef: dict
    se: dict
    n_rows: int
    r2: float
    fixed_effect: dict = field(default_factory=dict)
    used_prior: list = field(default_factory=list)

    def as_rows(self):
        return [{"factor": LABELS[k], "key": k, "effect": round(self.coef[k], 4),
                 "uncertainty": round(self.se[k], 4), "from_prior": k in self.used_prior}
                for k in FEATURES]


def fit(panel: pd.DataFrame, ridge: float = 1.0) -> tuple[ShareFit, pd.DataFrame]:
    d = panel.dropna(subset=["y_rel"] + FEATURES).copy()
    used_prior = []
    if len(d) < 50:
        coef = dict(PRIOR)
        se = {k: abs(v) * 0.5 for k, v in PRIOR.items()}
        panel = panel.copy()
        panel["fitted"] = np.nan
        panel["residual"] = np.nan
        return ShareFit(coef, se, len(d), float("nan"), {}, list(FEATURES)), panel

    # Compare each restaurant with itself over time (removes baseline appeal)
    means = d.groupby("unit")[["y_rel"] + FEATURES].transform("mean")
    yw = (d["y_rel"] - means["y_rel"]).to_numpy()
    Xw = (d[FEATURES] - means[FEATURES]).to_numpy()

    # Features that never vary can't be learned: use the prior for them
    scale = Xw.std(axis=0)
    active = scale > 1e-6
    for k, a in zip(FEATURES, active):
        if not a:
            used_prior.append(k)

    Xa = Xw[:, active] / scale[active]
    A = Xa.T @ Xa + ridge * np.eye(Xa.shape[1])
    b_std = np.linalg.solve(A, Xa.T @ yw)
    resid = yw - Xa @ b_std
    dof = max(len(yw) - Xa.shape[1] - d["unit"].nunique(), 1)
    sigma2 = resid @ resid / dof
    cov = sigma2 * np.linalg.inv(A)
    b = b_std / scale[active]
    se_a = np.sqrt(np.diag(cov)) / scale[active]

    coef, se = {}, {}
    j = 0
    for k, a in zip(FEATURES, active):
        if a:
            coef[k], se[k] = float(b[j]), float(se_a[j])
            j += 1
        else:
            coef[k], se[k] = PRIOR[k], abs(PRIOR[k]) * 0.5

    ss_tot = (yw ** 2).sum()
    r2 = float(1 - (resid @ resid) / ss_tot) if ss_tot > 0 else float("nan")

    # Baseline appeal per restaurant, then fitted values and leftovers for every row
    beta = np.array([coef[k] for k in FEATURES])
    fe = (d["y_rel"] - d[FEATURES].to_numpy() @ beta).groupby(d["unit"]).mean()
    panel = panel.copy()
    X_all = panel[FEATURES].to_numpy()
    panel["fitted"] = panel["unit"].map(fe) + X_all @ beta
    panel["residual"] = panel["y_rel"] - panel["fitted"]
    return ShareFit(coef, se, len(d), r2, fe.to_dict(), used_prior), panel


def new_share(share, n, delta_u):
    """Slice after one restaurant's appeal changes by delta_u, others unchanged."""
    # The fitted effects are on "relative" features, which move by (1 - 1/n) of a
    # change while the relative slice also moves by (1 - 1/n) of the appeal
    # change; the two cancel, so delta_u is the restaurant's own appeal change.
    share = np.clip(share, 1e-6, 1 - 1e-6)
    up = share * np.exp(np.asarray(delta_u))
    return up / (up + (1 - share))
