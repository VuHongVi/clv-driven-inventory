"""Group products by value, to test whether valuable products or customers deserve their own stock rule."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import HALVES, KEY_CUSTOMER_SHARE, YEAR


def key_customers(lines: pd.DataFrame) -> pd.Index:
    """The customers with the highest sales in these lines. Lines without a customer do not count."""
    known = lines[lines["customer_key"] != "unknown"]
    sales = known.groupby("customer_key")["sales_gbp"].sum().sort_values(ascending=False, kind="stable")
    return sales.index[: round(KEY_CUSTOMER_SHARE * len(sales))]


def value_segments(
    lines: pd.DataFrame, products: np.ndarray, managed: dict[str, np.ndarray]
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, pd.Index]]:
    """ABC class and share of key customers per product, known at the start of each half-year."""
    abc, reliance, key = {}, {}, {}
    for half, (start, _) in HALVES.items():
        year = lines[lines["week"].between(start - YEAR, start - 1)]
        key[half] = key_customers(year)
        sales = year.groupby("product_key")["sales_gbp"].sum().reindex(products, fill_value=0).to_numpy()
        sales_key = year[year["customer_key"].isin(key[half])].groupby("product_key")["sales_gbp"].sum()
        sales_key = sales_key.reindex(products, fill_value=0).to_numpy()

        steered = np.where(managed[half], sales, 0.0)
        order = np.argsort(-steered, kind="stable")
        cumulative = np.empty(len(products))
        cumulative[order] = np.cumsum(steered[order]) / steered.sum()
        abc[half] = np.where(cumulative <= 0.80, 0, np.where(cumulative <= 0.95, 1, 2))

        share = np.divide(sales_key, sales, out=np.zeros(len(products)), where=sales > 0)
        reliance[half] = np.searchsorted(np.quantile(share[managed[half]], [1 / 3, 2 / 3]), share)
    return abc, reliance, key
