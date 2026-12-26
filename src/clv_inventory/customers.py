"""Which customers are worth a call? State of every customer on a day, scores and backtests."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata

from .config import CALL_THRESHOLD, DECISION_DAY, FIRST_WEEK, HORIZON_WEEKS, KEY_CUSTOMER_SHARE, YEAR
from .purchase_model import PurchaseModel, fit_order_value, fit_purchase_model
from .season import SeasonalClock


def orders_per_week(days: pd.DataFrame) -> np.ndarray:
    week = (days["date_day"] - pd.Timestamp(FIRST_WEEK)).dt.days // 7
    return np.bincount(week.to_numpy(int)).astype(float)


def customer_state(days: pd.DataFrame, today: date) -> pd.DataFrame:
    """What was known about each customer on the morning of `today`. One row per customer."""
    now = pd.Timestamp(today)
    known = days[days["date_day"] < now]
    last_year = known[known["date_day"] >= now - pd.Timedelta(weeks=YEAR)]
    grouped = known.groupby("customer_key")
    state = pd.DataFrame(
        {
            "first_order": grouped["date_day"].min(),
            "last_order": grouped["date_day"].max(),
            "n_orders": grouped.size(),
            "sales": grouped["sales_gbp"].sum(),
            "first_order_sales": grouped["sales_gbp"].first(),
        }
    )
    state["sales_last_52w"] = last_year.groupby("customer_key")["sales_gbp"].sum()
    state["sales_last_52w"] = state["sales_last_52w"].fillna(0.0)
    repeat = state["n_orders"] - 1
    state["repeat_order_value"] = np.where(
        repeat > 0, (state["sales"] - state["first_order_sales"]) / repeat.clip(lower=1), 0.0
    )
    active_span = (state["last_order"] - state["first_order"]).dt.days / 7
    state["usual_gap_weeks"] = np.where(repeat > 0, active_span / repeat.clip(lower=1), np.nan)
    state["silent_weeks"] = (now - state["last_order"]).dt.days / 7
    n_key = round(KEY_CUSTOMER_SHARE * int((state["sales_last_52w"] > 0).sum()))
    state["is_key"] = state["sales_last_52w"].rank(ascending=False, method="first") <= n_key
    return state


def add_scores(
    state: pd.DataFrame, today: date, clock: SeasonalClock | None
) -> tuple[pd.DataFrame, PurchaseModel]:
    """Chance of being active and expected orders and sales over the next 26 weeks.

    Without a clock, time is measured in calendar weeks: the standard BG/NBD model.
    """
    if clock is None:
        recency = (state["last_order"] - state["first_order"]).dt.days.to_numpy(float) / 7
        age = (pd.Timestamp(today) - state["first_order"]).dt.days.to_numpy(float) / 7
        horizon = float(HORIZON_WEEKS)
    else:
        first, last, now = clock(state["first_order"]), clock(state["last_order"]), clock(today)
        recency, age = last - first, now - first
        horizon = clock(today + timedelta(weeks=HORIZON_WEEKS)) - now
    x = state["n_orders"].to_numpy(float) - 1
    model = fit_purchase_model(x, recency, age)
    scored = state.assign(
        p_active=model.probability_active(x, recency, age),
        expected_orders=model.expected_orders(x, recency, age, horizon),
        order_value=fit_order_value(x, state["repeat_order_value"].to_numpy(float)),
    )
    scored["expected_sales"] = scored["expected_orders"] * scored["order_value"]
    return scored, model


def outcome(days: pd.DataFrame, state: pd.DataFrame, today: date) -> pd.DataFrame:
    """Orders and sales of each customer in the 26 weeks from `today` on."""
    now = pd.Timestamp(today)
    window = days[
        (days["date_day"] >= now) & (days["date_day"] < now + pd.Timedelta(weeks=HORIZON_WEEKS))
    ].groupby("customer_key")["sales_gbp"]
    return pd.DataFrame(
        {"orders": window.size(), "sales": window.sum()}, index=state.index, dtype=float
    ).fillna(0.0)


def call_list(scored: pd.DataFrame) -> pd.DataFrame:
    """Key customers who are late by their own rhythm, the largest expected loss first."""
    late = scored[scored["is_key"] & (scored["n_orders"] >= 2) & (scored["p_active"] < CALL_THRESHOLD)]
    at_risk = (1 - late["p_active"]) * late["sales_last_52w"]
    return late.assign(sales_at_risk=at_risk).sort_values("sales_at_risk", ascending=False)


def area_under_curve(score: np.ndarray, happened: np.ndarray) -> float:
    """Chance that a random customer who left has a higher score than a random one who stayed."""
    n_yes, n_no = happened.sum(), (~happened).sum()
    return float((rankdata(score)[happened].sum() - n_yes * (n_yes + 1) / 2) / (n_yes * n_no))


def share_captured(score: pd.Series, sales: pd.Series, top: float) -> float:
    """Share of all later sales that comes from the customers ranked in the top fraction."""
    chosen = score.sort_values(ascending=False, kind="stable").index[: int(len(score) * top)]
    return float(sales.loc[chosen].sum() / sales.sum())


def backtest(days: pd.DataFrame, cutoffs: list[date]) -> pd.DataFrame:
    """Score customers on past days and compare with what they did in the 26 weeks after."""
    records = []
    for today in cutoffs:
        state = customer_state(days, today)
        truth = outcome(days, state, today)
        known = days[days["date_day"] < pd.Timestamp(today)]
        clock = SeasonalClock(orders_per_week(known), today)
        plain, _ = add_scores(state, today, None)
        seasonal, _ = add_scores(state, today, clock)
        steady = state["is_key"] & (state["n_orders"] >= 2)
        gone = (truth.loc[steady, "orders"] == 0).to_numpy()
        listed = call_list(seasonal).index
        others = state.index[steady].difference(listed)
        # What key customers as a group did against last year sets what is normal for this half-year.
        key = state["is_key"]
        normal = truth.loc[key, "sales"].sum() / (state.loc[key, "sales_last_52w"].sum() / 2)
        usual_sales = state.loc[listed, "sales_last_52w"].sum() / 2 * normal
        records.append(
            {
                "cutoff": today,
                "n_customers": len(state),
                "orders_ratio_plain": plain["expected_orders"].sum() / truth["orders"].sum(),
                "orders_ratio_seasonal": seasonal["expected_orders"].sum() / truth["orders"].sum(),
                "sales_ratio_seasonal": seasonal["expected_sales"].sum() / truth["sales"].sum(),
                "auc_plain": area_under_curve(1 - plain.loc[steady, "p_active"].to_numpy(), gone),
                "auc_seasonal": area_under_curve(1 - seasonal.loc[steady, "p_active"].to_numpy(), gone),
                "auc_recency": area_under_curve(state.loc[steady, "silent_weeks"].to_numpy(), gone),
                "top_decile_model": share_captured(seasonal["expected_sales"], truth["sales"], 0.1),
                "top_decile_last_year": share_captured(state["sales_last_52w"], truth["sales"], 0.1),
                "top_decile_perfect": share_captured(truth["sales"], truth["sales"], 0.1),
                "n_listed": len(listed),
                "listed_gone_share": float((truth.loc[listed, "orders"] == 0).mean()),
                "others_gone_share": float((truth.loc[others, "orders"] == 0).mean()),
                "listed_usual_sales": usual_sales,
                "listed_sales": truth.loc[listed, "sales"].sum(),
            }
        )
    return pd.DataFrame(records)


def names_needed(base_rate: float, rise: float, power: float = 0.8) -> int:
    """Customers that a half-half test needs to prove a rise of `rise` in the share that comes back."""
    after = base_rate + rise
    spread = base_rate * (1 - base_rate) + after * (1 - after)
    per_group = (norm.ppf(0.975) + norm.ppf(power)) ** 2 * spread / rise**2
    return int(2 * np.ceil(per_group))


def new_names_per_month(days: pd.DataFrame) -> float:
    """How many customers enter the call list in a month? Measured on the last six months."""
    lists = []
    for months_ago in range(6, -1, -1):
        today = DECISION_DAY - timedelta(weeks=round(months_ago * YEAR / 12))
        known = days[days["date_day"] < pd.Timestamp(today)]
        clock = SeasonalClock(orders_per_week(known), today)
        scored, _ = add_scores(customer_state(days, today), today, clock)
        lists.append(set(call_list(scored).index))
    seen, new = set(lists[0]), []
    for names in lists[1:]:
        new.append(len(names - seen))
        seen |= names
    return float(np.mean(new))
