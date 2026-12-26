"""Every choice the analysis makes, in one place. docs/decision_log.md gives the reasons."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATABASE = Path(os.environ.get("RETAIL_DB", ROOT / "data" / "warehouse.duckdb"))
MODEL_OUTPUT = ROOT / "data" / "model_output"
FIGURES = ROOT / "figures"
METRICS = ROOT / "results" / "metrics.json"

FIRST_WEEK = date(2009, 11, 30)  # Monday of week 0
DECISION_DAY = date(2011, 12, 10)  # the day after the data ends
YEAR = 52
SEED = 7

# Three business assumptions. The workbook has no costs and no stock levels. The Power BI report lets
# the reader change them.
GROSS_MARGIN = 0.40  # of the selling price
HOLDING_COST = 0.25  # of the stock value at cost, per year
LEAD_TIME = 4  # weeks between order and delivery

# Stock rule
LEAD_TIMES = [1, 2, 3, 4, 6, 8]
FASTER_LEAD_TIME = 2
COVERS = [0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 2.8, 3.2, 3.7, 4.3, 5.0, 6.0]
SAFETY_FACTORS = [0.0, 0.3, 0.6, 0.9, 1.2, 1.28, 1.5, 1.64, 1.8, 2.05, 2.33, 2.6, 3.0, 3.5, 4.0, 5.0]
LEVEL_WEEKS = 12  # weeks of sales that set the current level of a product
LEVEL_WEEKS_TRIED = [4, 8, 12, 26]
SEASON_WEIGHTS_TRIED = [0.0, 0.5, 1.0]
HISTORY_WEEKS = 26  # a product needs this much history,
MIN_SELLING_WEEKS = 10  # and sales in this many of those weeks, to be steered by a rule
HALVES = {"first": (54, 80), "second": (80, 105)}  # 13 Dec 2010 to 12 June 2011, 13 June to 4 Dec 2011
KEY_CUSTOMER_SHARE = 0.20  # the customers with the highest sales in the last 52 weeks
TEXTBOOK_FACTORS = {"A": 2.05, "B": 1.64, "C": 1.28}  # service levels of 98%, 95% and 90%
RESERVE_WEEKS = [0, 1, 2, 3]
BOOTSTRAP_DRAWS = 2000

# Customers
HORIZON_WEEKS = 26
CUTOFFS = [
    date(2010, 12, 13), date(2011, 1, 10), date(2011, 2, 7), date(2011, 3, 14),
    date(2011, 4, 11), date(2011, 5, 16), date(2011, 6, 13),
]  # fmt: skip
CALL_THRESHOLD = 0.90  # call key customers whose chance of still being active is below this
