import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.dummy_data import TRUE, generate
from backend.service import Engine


@pytest.fixture(scope="module")
def engine_and_truth():
    scrape, ads, truth = generate(seed=3, days=90)
    e = Engine()
    e.load(scrape, ads, "test")
    return e, truth


def test_order_proxy_tracks_true_orders(engine_and_truth):
    e, truth = engine_and_truth
    t = truth.assign(date=pd.to_datetime(truth["date"]))
    p = e.panel.merge(t, on=["date", "platform", "restaurant_id"])
    p["true7"] = p.groupby("unit")["true_orders"].transform(lambda x: x.rolling(7, min_periods=3).mean())
    assert p[["orders_likely", "true7"]].corr().iloc[0, 1] > 0.9


def test_discount_effect_recovered(engine_and_truth):
    e, _ = engine_and_truth
    b = e.fit.coef["pull_rel"]
    assert abs(b - TRUE["pull"]) < 0.5, b


def test_ad_pushes_detected(engine_and_truth):
    e, _ = engine_and_truth
    assert len(e.bursts) > 0


@pytest.mark.parametrize("budget,mode", [(0, "bold"), (100, "bold"), (1000, "bold"), (5000, "careful")])
def test_plan_respects_budget_and_limit(engine_and_truth, budget, mode):
    e, _ = engine_and_truth
    rid = e.scrape.loc[e.scrape["is_client"] == 1, "restaurant_id"].iloc[0]
    p = e.plan(rid, budget, mode)
    assert p["spent"] <= budget + 1e-6
    assert abs(p["spent"] + p["kept"] - budget) < 1e-6
    for line in p["lines"]:
        if line["spend"] > 0:
            assert line["cost_per_extra_order"] <= p["max_cost_per_order"] * 1.01
        if line["lever"] == "discount" and line["spend"] > 0:
            assert line["detail"]["suggested_rupees_off"] >= 20


def test_api_end_to_end():
    from backend.api import app
    with TestClient(app) as c:
        assert c.post("/api/data/dummy?seed=5&days=60").status_code == 200
        rest = c.get("/api/restaurants").json()
        rid = next(r["restaurant_id"] for r in rest if r["is_client"])
        assert c.get(f"/api/timeline/{rid}/swiggy").status_code == 200
        assert c.get("/api/model").status_code == 200
        r = c.post("/api/plan", json={"restaurant_id": rid, "budget": 500})
        assert r.status_code == 200 and "lines" in r.json()
        # Bad input gives a readable 400
        bad = c.post("/api/data/paste", json={"scrape_csv": "date,platform\n2026-01-01,swiggy\n"})
        assert bad.status_code == 400 and "missing columns" in bad.json()["detail"]
        # Paste round-trip with the template
        tmpl = c.get("/api/template/scrape").text
        assert tmpl.startswith("date,platform")
