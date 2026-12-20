"""Input formats: what the scraper output and the optional ads log must look like."""

import pandas as pd

SCRAPE_COLUMNS = {
    "date": "YYYY-MM-DD, one snapshot per day",
    "platform": "swiggy or zomato",
    "restaurant_id": "stable id; the same restaurant keeps the same id on both platforms",
    "restaurant_name": "display name",
    "locality": "area, e.g. Koramangala",
    "cuisine": "main cuisine, e.g. North Indian",
    "is_client": "1 for our pilot restaurants, 0 for competitors",
    "rating": "star rating shown, e.g. 4.2",
    "rating_count": "exact number of ratings (not '1K+')",
    "offer_type": "none, percent, flat or bogo",
    "offer_value": "percent: % off (e.g. 40); flat: rupees off (e.g. 75); else 0",
    "offer_cap": "max rupees off for percent offers, 0 if no cap",
    "min_order": "minimum order value for the offer, 0 if none",
    "aov_estimate": "typical order value in rupees (e.g. from menu prices)",
    "delivery_time_min": "delivery time shown, in minutes",
}

ADS_COLUMNS = {
    "date": "YYYY-MM-DD",
    "platform": "swiggy or zomato",
    "restaurant_id": "must match the scrape file",
    "ad_spend": "rupees spent on ads that day (owner-reported, rough is fine)",
}


class InputError(ValueError):
    pass


def validate_scrape(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in SCRAPE_COLUMNS if c not in df.columns]
    if missing:
        raise InputError(f"Scrape file is missing columns: {', '.join(missing)}")
    df = df[list(SCRAPE_COLUMNS)].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["date"].isna().any():
        raise InputError("Some dates could not be read. Use YYYY-MM-DD.")
    for col in ["platform", "restaurant_id", "restaurant_name", "locality", "cuisine", "offer_type"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    df["platform"] = df["platform"].str.lower()
    df["offer_type"] = df["offer_type"].str.lower().replace({"": "none"})
    num_cols = ["is_client", "rating", "rating_count", "offer_value", "offer_cap",
                "min_order", "aov_estimate", "delivery_time_min"]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df["rating_count"].isna().any():
        raise InputError("rating_count must be a number on every row (exact counts, not '1K+').")
    if (df["aov_estimate"].fillna(0) <= 0).any():
        raise InputError("aov_estimate must be a positive number on every row.")
    df[["offer_value", "offer_cap", "min_order", "is_client"]] = (
        df[["offer_value", "offer_cap", "min_order", "is_client"]].fillna(0))
    df["rating"] = df["rating"].fillna(df.groupby("restaurant_id")["rating"].transform("median"))
    df["delivery_time_min"] = df["delivery_time_min"].fillna(df["delivery_time_min"].median())
    df["is_client"] = df["is_client"].astype(int)
    bad = set(df["offer_type"]) - {"none", "percent", "flat", "bogo"}
    if bad:
        raise InputError(f"Unknown offer_type values: {', '.join(sorted(bad))}")
    dup = df.duplicated(["date", "platform", "restaurant_id"])
    if dup.any():
        df = df[~dup]
    return df.sort_values(["platform", "restaurant_id", "date"]).reset_index(drop=True)


def validate_ads(df: pd.DataFrame | None) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=list(ADS_COLUMNS))
    missing = [c for c in ADS_COLUMNS if c not in df.columns]
    if missing:
        raise InputError(f"Ads file is missing columns: {', '.join(missing)}")
    df = df[list(ADS_COLUMNS)].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["platform"] = df["platform"].astype(str).str.lower().str.strip()
    df["restaurant_id"] = df["restaurant_id"].astype(str).str.strip()
    df["ad_spend"] = pd.to_numeric(df["ad_spend"], errors="coerce").fillna(0)
    return df.dropna(subset=["date"])
