from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from clv_inventory import customers


def order_days(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    table = pd.DataFrame(rows, columns=["customer_key", "date_day", "sales_gbp"])
    table["date_day"] = pd.to_datetime(table["date_day"])
    return table.sort_values(["customer_key", "date_day"], ignore_index=True)


@pytest.fixture
def days() -> pd.DataFrame:
    return order_days(
        [
            ("A", "2010-01-04", 100), ("A", "2010-03-01", 200), ("A", "2010-04-26", 300),
            ("B", "2010-06-07", 50),
            ("C", "2010-01-04", 10), ("C", "2011-02-07", 999),
        ]
    )  # fmt: skip


def test_state_only_knows_the_past(days):
    state = customers.customer_state(days, date(2011, 1, 10))
    assert state.loc["C", "n_orders"] == 1
    assert state.loc["C", "sales"] == 10


def test_state_measures_each_customers_own_rhythm(days):
    state = customers.customer_state(days, date(2010, 6, 21))
    assert state.loc["A", "usual_gap_weeks"] == pytest.approx(8)
    assert state.loc["A", "silent_weeks"] == pytest.approx(8)
    assert state.loc["A", "repeat_order_value"] == pytest.approx(250)
    assert np.isnan(state.loc["B", "usual_gap_weeks"])


def test_outcome_counts_the_26_weeks_from_that_day_on(days):
    today = date(2010, 9, 6)
    truth = customers.outcome(days, customers.customer_state(days, today), today)
    assert truth["orders"].to_dict() == {"A": 0, "B": 0, "C": 1}


def test_call_list_holds_late_key_customers_only():
    scored = pd.DataFrame(
        {
            "is_key": [True, True, False, True],
            "n_orders": [9, 9, 9, 1],
            "p_active": [0.4, 0.95, 0.1, 0.2],
            "sales_last_52w": [1000.0, 5000.0, 900.0, 800.0],
        },
        index=["late", "fine", "small", "one order"],
    )
    listed = customers.call_list(scored)
    assert listed.index.tolist() == ["late"]
    assert listed["sales_at_risk"].iloc[0] == pytest.approx(600)


def test_area_under_curve():
    gone = np.array([True, True, False, False])
    assert customers.area_under_curve(np.array([4.0, 3, 2, 1]), gone) == 1
    assert customers.area_under_curve(np.array([1.0, 2, 3, 4]), gone) == 0
    assert customers.area_under_curve(np.ones(4), gone) == 0.5


def test_share_captured():
    sales = pd.Series([70.0, 20, 5, 5], index=list("abcd"))
    assert customers.share_captured(pd.Series([4, 3, 2, 1], index=list("abcd")), sales, 0.25) == 0.7


def test_names_needed_gives_the_promised_power():
    base, rise = 0.55, 0.15
    n = customers.names_needed(base, rise) // 2
    rng = np.random.default_rng(0)
    called, control = rng.binomial(n, base + rise, 20_000) / n, rng.binomial(n, base, 20_000) / n
    pooled = (called + control) / 2
    z = (called - control) / np.sqrt(2 * pooled * (1 - pooled) / n)
    assert np.mean(z > 1.96) == pytest.approx(0.8, abs=0.02)
