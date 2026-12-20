# Restaurant spend optimizer (CM2: ads + discounts)

Tells a small restaurant where its next rupee of marketing should go: ads or discounts,
Swiggy or Zomato. It uses only data a scraper can see, and judges every option by one
number: **cost per extra order**.

Status: experiment / pilot (10 restaurants). Runs on dummy data until real scraper output is loaded.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.api:app --reload
```

Open http://localhost:8000. It starts with the sample data in `data/sample/`.

Run the tests: `pytest -q`

## Using your own data

On the **Data** tab, upload or paste:

1. **Scrape CSV (required)**: one row per restaurant × platform × day, for our restaurants *and* their competitors.
   Columns: `date, platform, restaurant_id, restaurant_name, locality, cuisine, is_client, rating, rating_count,
   offer_type, offer_value, offer_cap, min_order, aov_estimate, delivery_time_min`.
   The Data tab lists what each column means and has a template to download.
2. **Ad log CSV (optional)**: `date, platform, restaurant_id, ad_spend`. These are owner-reported ad days for our
   restaurants; rough amounts are fine. Without it, ads are sized from the industry prior.

Most important field: **exact `rating_count`**. Counts rounded to "1K+" hide the daily changes the model reads orders from.

To regenerate the dummy files: `python -m backend.dummy_data`

## How the algorithm works

| Step | File | In plain words |
| --- | --- | --- |
| 1. Orders from ratings | `backend/pipeline.py` | New ratings per day (7-day average) are a pulse of orders. Turned into orders with an assumed rating share, so absolute numbers are a range. |
| 2. Ranking as share of the pie | `backend/share_model.py` | Each restaurant's slice of its competitor group's orders is explained by its offer, rating, delivery time and last week's momentum, all compared with competitors. Effects are learned mostly from competitors switching offers on and off. |
| 3. Ads, inferred | `backend/ads_model.py` | Runs of days where a slice jumps and nothing visible explains it are flagged as likely ad pushes. Owner ad logs, if given, calibrate extra orders per rupee. Otherwise: ₹5–15 per click prior. Diminishing returns. |
| 4. Discounts | `backend/discount_model.py` | Real offer levels (₹20 off and up, ₹10 steps) are scored: extra orders vs daily cost. The discount is paid on all orders, including ones that would have come anyway. |
| 5. Allocation | `backend/allocator.py` | Tries every offer level per platform, fills the rest with ads ₹10 at a time, and keeps the plan with the most extra orders where every rupee stays under the owner's limit per extra order. Unspent money = "keep it". |

All starting assumptions live in `backend/config.py`, each with low / likely / high values.

## Layout

```
backend/
  api.py            FastAPI app + serves the website
  service.py        runs the steps, answers the website
  pipeline.py       step 1
  share_model.py    step 2
  ads_model.py      step 3
  discount_model.py step 4
  allocator.py      step 5
  config.py         assumptions
  schema.py         input columns and validation
  dummy_data.py     simulated scrape data (with hidden true orders, for testing)
frontend/           index.html, app.js, styles.css, vendor/chart.umd.min.js
data/sample/        dummy scrape.csv and ads_log.csv
tests/              pytest
```

## Known limits

- Absolute order counts depend on the assumed rating share (5–12%). Comparisons and trends don't.
- Ads are inferred, not observed. Owner ad logs are the only real check.
- Delivery time often doesn't change within a restaurant, so its effect usually falls back to the assumption.
- ONDC isn't scraped yet, so it's not in recommendations.
- Data is held in memory. Restarting the server reloads the sample data.
