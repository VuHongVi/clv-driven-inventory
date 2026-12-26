"""Read the dbt marts the model needs and write the model output that dbt tests afterwards."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from .config import DATABASE, FIRST_WEEK, MODEL_OUTPUT


def query(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        return connection.execute(sql).df()


def write_output(name: str, table: pd.DataFrame) -> None:
    MODEL_OUTPUT.mkdir(parents=True, exist_ok=True)
    table.to_parquet(MODEL_OUTPUT / f"{name}.parquet", index=False)


@dataclass
class Demand:
    """Weekly demand as matrices: one row per product, one column per week since FIRST_WEEK."""

    products: np.ndarray
    regular: np.ndarray  # units, without bulk orders
    bulk: np.ndarray  # units in bulk orders
    price: np.ndarray  # average selling price
    first_week: np.ndarray  # week of the first sale

    @property
    def total(self) -> np.ndarray:
        return self.regular + self.bulk

    @property
    def n_weeks(self) -> int:
        return self.regular.shape[1]


def load_demand() -> Demand:
    table = query(
        f"""
        select
            product_key,
            date_diff('week', date '{FIRST_WEEK}', week_start_date) as week,
            regular_units,
            bulk_units,
            regular_sales_gbp + bulk_sales_gbp as sales_gbp
        from marts.fct_product_week
        order by product_key, week_start_date
        """
    )
    products, row = np.unique(table["product_key"].to_numpy(str), return_inverse=True)
    week = table["week"].to_numpy(int)
    matrices = {}
    for column in ("regular_units", "bulk_units", "sales_gbp"):
        matrix = np.zeros((len(products), week.max() + 1))
        matrix[row, week] = table[column].to_numpy(float)
        matrices[column] = matrix
    regular, bulk = matrices["regular_units"], matrices["bulk_units"]
    units = (regular + bulk).sum(axis=1)
    price = np.divide(matrices["sales_gbp"].sum(axis=1), units, out=np.zeros(len(products)), where=units > 0)
    first = table.groupby("product_key")["week"].min().loc[products].to_numpy(int)
    return Demand(products, regular, bulk, price, first)


def load_regular_lines() -> pd.DataFrame:
    """Regular order lines of known and unknown customers, for the share of key customers."""
    return query(
        f"""
        select
            product_key,
            customer_key,
            date_diff('week', date '{FIRST_WEEK}', cast(date_trunc('week', date_day) as date)) as week,
            sum(units) as units,
            sum(sales_gbp) as sales_gbp
        from marts.fct_order_line
        where not is_bulk_order
        group by all
        order by all
        """
    )


def load_order_days() -> pd.DataFrame:
    table = query("select * from marts.mart_customer_order_day order by customer_key, date_day")
    table["date_day"] = pd.to_datetime(table["date_day"])
    return table
