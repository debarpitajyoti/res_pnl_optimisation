"""Assumptions the model starts from.

Every number here is a starting guess, not a measured fact. The model replaces
or tightens them as data comes in. Each one has a low and a high value so the
tool can show a range instead of one confident number.
"""

PLATFORMS = ["swiggy", "zomato"]

# Share of orders that leave a rating. Unknown; assumed. Only affects absolute
# order counts, not comparisons between similar restaurants.
RATING_RATE = {
    "swiggy": {"low": 0.05, "likely": 0.08, "high": 0.12},
    "zomato": {"low": 0.05, "likely": 0.08, "high": 0.12},
}

# Commission (CM1). Out of scope for decisions; used only to show
# "extra revenue after commission" next to marketing spend.
COMMISSION = {"swiggy": 0.30, "zomato": 0.30}

# Ads: industry reports put sponsored listings at roughly Rs 5-15 per click.
ADS_PRIOR = {
    "cpc": {"low": 15.0, "likely": 10.0, "high": 5.0},  # "low" = pessimistic
    "click_to_order": {"low": 0.06, "likely": 0.10, "high": 0.14},
    "incremental_share": {"low": 0.4, "likely": 0.6, "high": 0.8},
    # Most an ad push can add, as a share of baseline orders, used only when
    # no ad-like jumps have been detected in the data yet.
    "max_lift": {"low": 0.15, "likely": 0.30, "high": 0.45},
}

# Discounts
REDEMPTION_RATE = 0.85    # share of orders that use an active offer
BOGO_EQUIVALENT = 0.35    # buy-one-get-one ~ this share of the order value off
DISCOUNT_SATURATION = 0.20  # depth at which a discount's pull is ~63% used up
MAX_DISCOUNT_DEPTH = 0.50   # never recommend more than 50% of order value off
MIN_OFFER_RUPEES = 20       # smallest offer worth showing customers
OFFER_STEP_RUPEES = 10      # offers are suggested in Rs 10 steps

# Order proxy smoothing
ROLLING_DAYS = 7
MOMENTUM_LAG_DAYS = 7

# Ad-burst detection on the share model's leftovers
BURST_Z = 1.5         # a day counts as "unexplained jump" above this z-score
BURST_MIN_DAYS = 3    # a burst must last at least this many days

# Allocator
COIN = 10.0                       # budget is spent in Rs 10 coins
DEFAULT_MAX_COST_SHARE_OF_AOV = 0.25  # default limit per extra order
