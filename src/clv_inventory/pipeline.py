"""Run the full analysis: replay the stock rules, score the customers, save tables and numbers.

Run:  python -m clv_inventory
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta

import numpy as np
import pandas as pd

from . import customers
from .config import (
    BOOTSTRAP_DRAWS,
    CALL_THRESHOLD,
    COVERS,
    CUTOFFS,
    DECISION_DAY,
    FASTER_LEAD_TIME,
    FIRST_WEEK,
    GROSS_MARGIN,
    HALVES,
    HOLDING_COST,
    LEAD_TIME,
    LEAD_TIMES,
    LEVEL_WEEKS_TRIED,
    METRICS,
    RESERVE_WEEKS,
    SAFETY_FACTORS,
    SEASON_WEIGHTS_TRIED,
    SEED,
    TEXTBOOK_FACTORS,
    YEAR,
)
from .data import Demand, load_demand, load_order_days, load_regular_lines, write_output
from .demand import expected_units, managed_products
from .season import SeasonalClock
from .segments import value_segments
from .stock_policy import (
    WEEKS,
    Assumptions,
    Judge,
    Replay,
    Rule,
    Verdict,
    replay,
    saving,
    serve_key_customers_first,
    stock_targets,
    week_by_week,
)

SIMPLE = Rule()
QUOTED = Rule(quotes_bulk=True)
RECOMMENDED = Rule(quotes_bulk=True, season=1.0)
FASTER = Rule(quotes_bulk=True, season=1.0, lead_time=FASTER_LEAD_TIME)
RULES = {"simple": SIMPLE, "bulk_quoted": QUOTED, "recommended": RECOMMENDED}


def replay_table(demand: Demand) -> pd.DataFrame:
    """Stock and lost sales for every rule, lead time, half-year and cover.

    Power BI turns these totals into money, so a reader can change margin, holding cost and lead time.
    """
    records = []
    for name, rule in RULES.items():
        for lead_time in LEAD_TIMES:
            result = replay(demand, Rule(rule.quotes_bulk, rule.season, lead_time))
            for half, r in result.items():
                for i, cover in enumerate(COVERS):
                    records.append(
                        {
                            "rule_key": name,
                            "lead_time_weeks": lead_time,
                            "half_year": half,
                            "cover": cover,
                            "n_weeks": r.weeks,
                            "average_stock_gbp": r.stock[i].sum(),
                            "lost_sales_gbp": r.lost[i].sum(),
                            "wanted_sales_gbp": r.wanted.sum(),
                        }
                    )
    return pd.DataFrame(records)


def weekly_path(demand: Demand, covers: dict[str, float]) -> pd.DataFrame:
    """Stock and lost sales week by week, for the products that can be steered from the first week on."""
    start, end = HALVES["first"][0], HALVES["second"][1]
    rows = np.flatnonzero(managed_products(demand, start))
    price, records = demand.price[rows], []
    for name, cover in covers.items():
        rule = RULES[name]
        units = demand.regular if rule.quotes_bulk else demand.total
        weeks = range(start - rule.lead_time - 1, end)
        targets = stock_targets(units, rule, weeks)[[COVERS.index(cover)]][:, rows]
        outcome = week_by_week(units[rows][:, weeks], targets, rule.lead_time)
        for week, (stock, lost) in zip(weeks, outcome, strict=True):
            if week >= start:
                records.append(
                    {
                        "rule_key": name,
                        "week_start_date": FIRST_WEEK + timedelta(weeks=week),
                        "stock_gbp": float(stock[0] @ price),
                        "lost_sales_gbp": float(lost[0] @ price),
                    }
                )
    return pd.DataFrame(records)


def reserve_check(
    demand: Demand, lines: pd.DataFrame, key: dict[str, pd.Index], cover: float, assumptions: Assumptions
) -> pd.DataFrame:
    """What does it cost to keep the last units for key customers, and what does it protect?"""
    position = pd.Series(np.arange(len(demand.products)), index=demand.products)
    records = []
    for reserve_weeks in RESERVE_WEEKS:
        stock = lost_key = lost_other = 0.0
        for half, (start, end) in HALVES.items():
            rows = np.flatnonzero(managed_products(demand, start))
            weeks = range(start - LEAD_TIME - 1, end)
            chosen = lines[lines["customer_key"].isin(key[half]) & (lines["week"] < demand.n_weeks)]
            key_units = np.zeros_like(demand.regular)
            np.add.at(key_units, (position[chosen["product_key"]], chosen["week"]), chosen["units"])
            usual = np.stack([key_units[:, w - 8 : w].mean(axis=1) for w in weeks], axis=1)[rows]
            target = stock_targets(demand.regular, RECOMMENDED, weeks)[COVERS.index(cover)][rows]
            key_part = key_units[rows][:, weeks]
            s, k, o = serve_key_customers_first(
                key_part,
                demand.regular[rows][:, weeks] - key_part,
                target,
                reserve_weeks * usual,
                LEAD_TIME,
                start - weeks[0],
            )
            price = demand.price[rows]
            stock += s @ price * WEEKS[half] / sum(WEEKS.values())
            lost_key += k @ price * YEAR / sum(WEEKS.values())
            lost_other += o @ price * YEAR / sum(WEEKS.values())
        holding = stock * (1 - assumptions.gross_margin) * assumptions.holding_cost
        records.append(
            {
                "reserve_weeks": reserve_weeks,
                "average_stock_gbp": stock,
                "lost_sales_key_gbp": lost_key,
                "lost_sales_other_gbp": lost_other,
                "yearly_cost_gbp": holding + assumptions.gross_margin * (lost_key + lost_other),
            }
        )
    return pd.DataFrame(records)


def lever_table(
    demand: Demand, lines: pd.DataFrame, assumptions: Assumptions
) -> tuple[pd.DataFrame, dict, dict[str, Verdict], dict[str, dict[str, Replay]], Judge]:
    """Every idea on one scale: pounds per year against the rule without that idea."""
    managed = {half: managed_products(demand, start) for half, (start, _) in HALVES.items()}
    judge = Judge(managed["first"] | managed["second"], assumptions)
    results = {
        "simple": replay(demand, SIMPLE),
        "bulk_quoted": replay(demand, QUOTED),
        "recommended": replay(demand, RECOMMENDED),
        "faster_supply": replay(demand, FASTER),
        "safety_from_error": replay(demand, Rule(True, 1.0, safety_from_error=True)),
    }
    year = {name: judge.whole_year(result) for name, result in results.items()}
    learned = {name: judge.other_half(result) for name, result in results.items()}
    abc, reliance, key = value_segments(lines, demand.products, managed)

    records = []

    def add(lever: str, after: Verdict, before: Verdict, blind: tuple[Verdict, Verdict]) -> None:
        amount, low, high = saving(before, after)
        blind_amount, blind_low, blind_high = saving(blind[0], blind[1])
        records.append(
            {
                "lever_key": lever,
                "saving_gbp": amount,
                "saving_low_gbp": low,
                "saving_high_gbp": high,
                "saving_blind_gbp": blind_amount,
                "saving_blind_low_gbp": blind_low,
                "saving_blind_high_gbp": blind_high,
                "yearly_cost_after_gbp": after.cost,
                "average_stock_after_gbp": after.stock,
                "lost_share_after": after.lost_share,
            }
        )

    # Changes of the rule itself, one on top of the other.
    steps = ["simple", "bulk_quoted", "recommended", "faster_supply"]
    for lever, before, after in zip(
        ["quote_bulk", "follow_season", "faster_supply"], steps[:-1], steps[1:], strict=True
    ):
        add(lever, year[after], year[before], (learned[before], learned[after]))
    both = (learned["simple"], learned["recommended"])
    add("both_rule_changes", year["recommended"], year["simple"], both)

    # Ideas that treat valuable products or customers better, each on top of the recommended rule.
    # Sizes per class are always learned on the other half-year: the more classes, the easier it is
    # to look good on the weeks one has learned from.
    base = learned["recommended"]
    textbook = {
        half: np.array([SAFETY_FACTORS.index(factor) for factor in TEXTBOOK_FACTORS.values()])[abc[half]]
        for half in HALVES
    }
    one_level = {half: np.full(len(demand.products), SAFETY_FACTORS.index(2.05)) for half in HALVES}
    for lever, verdict in {
        "cover_per_abc_class": judge.other_half(results["recommended"], abc),
        "cover_per_customer_value": judge.other_half(results["recommended"], reliance),
        "textbook_service_levels": judge.fixed(results["safety_from_error"], textbook),
        "one_service_level": judge.fixed(results["safety_from_error"], one_level),
        "cover_per_product": judge.own_size_per_product(results["recommended"]),
    }.items():
        add(lever, verdict, base, (base, verdict))

    cover = COVERS[year["recommended"].choice["first"][0]]
    reserve = reserve_check(demand, lines, key, cover, assumptions)
    write_output("reserve_check", reserve)
    none, two = reserve.iloc[0], reserve[reserve["reserve_weeks"] == 2].iloc[0]
    amount = none["yearly_cost_gbp"] - two["yearly_cost_gbp"]
    records.append(
        {
            "lever_key": "reserve_for_key_customers",
            "saving_gbp": amount,
            "saving_blind_gbp": amount,
            "yearly_cost_after_gbp": two["yearly_cost_gbp"],
            "average_stock_after_gbp": two["average_stock_gbp"],
        }
    )
    protected = none["lost_sales_key_gbp"] - two["lost_sales_key_gbp"]
    given_up = two["lost_sales_other_gbp"] - none["lost_sales_other_gbp"]
    facts = {
        "n_products_managed": {half: int(m.sum()) for half, m in managed.items()},
        "managed_share_of_sales": float(
            sum(
                (demand.regular[managed[h]][:, a:b].sum(axis=1) @ demand.price[managed[h]])
                for h, (a, b) in HALVES.items()
            )
            / sum((demand.regular[:, a:b].sum(axis=1) @ demand.price) for a, b in HALVES.values())
        ),
        "reserve": {
            "protected_key_sales_gbp": float(protected),
            "lost_other_sales_gbp": float(given_up),
            "break_even_value_ratio": float(given_up / protected),
        },
    }
    return pd.DataFrame(records), facts, year | {"blind_simple": learned["simple"]}, results, judge


def product_policy(
    demand: Demand, results: dict[str, dict[str, Replay]], year: dict[str, Verdict], judge: Judge
) -> pd.DataFrame:
    """Stock and lost sales per product over the replayed year, for the simple and the recommended rule."""
    tables = []
    for name in ("simple", "recommended"):
        size = year[name].choice["first"][0]
        stock = sum(r.stock[size] * WEEKS[h] for h, r in results[name].items()) / sum(WEEKS.values())
        lost = sum(r.lost[size] for r in results[name].values()) * YEAR / sum(WEEKS.values())
        tables.append(
            pd.DataFrame(
                {
                    "product_key": demand.products[judge.managed],
                    "rule_key": name,
                    "average_stock_gbp": stock[judge.managed],
                    "lost_sales_gbp_per_year": lost[judge.managed],
                }
            )
        )
    return pd.concat(tables, ignore_index=True)


def targets_for_next_order(demand: Demand, covers: dict[str, float]) -> pd.DataFrame:
    """What the rules would order up to on the Monday after the data ends.

    The data stops on a Friday, so the last complete week is one week earlier. That week counts as the
    latest known one and the season is read for the five weeks that start on the coming Monday.
    """
    week = demand.n_weeks  # weeks before this one are complete
    horizon = LEAD_TIME + 1
    coming_monday = 1  # the decision is taken one week after the last complete week
    managed = managed_products(demand, week)
    recent = demand.regular[:, week - 12 : week].mean(axis=1)
    # The gap week is skipped by looking one week further ahead and leaving that week out.
    longer = expected_units(demand.regular, week, horizon + coming_monday, RECOMMENDED.season)
    gap = expected_units(demand.regular, week, coming_monday, RECOMMENDED.season)
    expected = longer - gap
    simple = expected_units(demand.total, week, horizon)
    normal = demand.regular[:, week - 26 : week].mean(axis=1)
    table = pd.DataFrame(
        {
            "product_key": demand.products,
            "average_price_gbp": demand.price,
            "weekly_units_recent": recent,
            "expected_units": expected,
            "target_units": np.ceil(covers["recommended"] * expected),
            "simple_target_units": np.ceil(covers["simple"] * simple),
            "bulk_limit_units": np.ceil(np.maximum(8 * normal, 24)),
        }
    )
    return table[managed].reset_index(drop=True)


def score_customers(days: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """State of every customer today, the call list, and how such a list did in the past."""
    clock = SeasonalClock(customers.orders_per_week(days), DECISION_DAY)
    state = customers.customer_state(days, DECISION_DAY)
    scored, model = customers.add_scores(state, DECISION_DAY, clock)
    listed = customers.call_list(scored)
    scored["is_on_call_list"] = scored.index.isin(listed.index)
    scored["sales_at_risk"] = np.where(
        scored["is_key"], (1 - scored["p_active"]) * scored["sales_last_52w"], 0.0
    )
    scored["call_rank"] = pd.Series(np.arange(1, len(listed) + 1), index=listed.index)
    columns = [
        *("n_orders", "sales_last_52w", "usual_gap_weeks", "silent_weeks", "p_active", "expected_orders"),
        *("is_key", "is_on_call_list", "call_rank", "sales_at_risk"),
    ]
    history = customers.backtest(days, CUTOFFS)
    n_listed = len(listed)
    return (
        scored.reset_index()[["customer_key", *columns]],
        history,
        {
            "n_active": int((state["sales_last_52w"] > 0).sum()),
            "n_key": int(state["is_key"].sum()),
            "key_share_of_sales": float(
                state.loc[state["is_key"], "sales_last_52w"].sum() / state["sales_last_52w"].sum()
            ),
            "purchase_model": {
                name: float(getattr(model, name)) for name in ("r", "alpha", "a", "b", "log_likelihood")
            },
            "call_list": {
                "threshold": CALL_THRESHOLD,
                "n_customers": n_listed,
                "sales_last_52w_gbp": float(listed["sales_last_52w"].sum()),
                "sales_at_risk_gbp": float(listed["sales_at_risk"].sum()),
            },
            "backtest": {
                "n_dates": len(history),
                "gone_share_listed": float(
                    np.average(history["listed_gone_share"], weights=history["n_listed"])
                ),
                "gone_share_others": float(history["others_gone_share"].mean()),
                "sales_kept_listed": float(
                    history["listed_sales"].sum() / history["listed_usual_sales"].sum()
                ),
                "dates_clock_beats_plain": int((history["auc_seasonal"] > history["auc_plain"]).sum()),
                "dates_clock_beats_silence": int((history["auc_seasonal"] > history["auc_recency"]).sum()),
                "auc_plain": float(history["auc_plain"].mean()),
                "auc_seasonal": float(history["auc_seasonal"].mean()),
                "auc_silence": float(history["auc_recency"].mean()),
                "orders_ratio_plain": [
                    float(history["orders_ratio_plain"].min()),
                    float(history["orders_ratio_plain"].max()),
                ],
                "orders_ratio_seasonal": [
                    float(history["orders_ratio_seasonal"].min()),
                    float(history["orders_ratio_seasonal"].max()),
                ],
                "top_decile_model": float(history["top_decile_model"].mean()),
                "top_decile_last_year": float(history["top_decile_last_year"].mean()),
            },
            "call_test": {
                "base_return_share": float(
                    1 - np.average(history["listed_gone_share"], weights=history["n_listed"])
                ),
                "new_names_per_month": customers.new_names_per_month(days),
            },
        },
    )


def setting_grid(demand: Demand, judge: Judge) -> list[dict]:
    """Does the result depend on the two settings of the forecast? Cost with the best cover for each."""
    records = []
    for level_weeks in LEVEL_WEEKS_TRIED:
        for season in SEASON_WEIGHTS_TRIED:
            verdict = judge.whole_year(replay(demand, Rule(True, season, level_weeks=level_weeks)))
            records.append(
                {"level_weeks": level_weeks, "season_weight": season, "yearly_cost_gbp": verdict.cost}
            )
    return records


def assumption_grid(table: pd.DataFrame) -> pd.DataFrame:
    """Saving of the recommended rule for other margins and holding costs, each rule at its best cover."""
    at_lead_time = table[table["lead_time_weeks"] == LEAD_TIME]
    records = []
    for margin in (0.3, 0.4, 0.5):
        for holding in (0.15, 0.25, 0.35):
            cost = {}
            for rule in ("simple", "recommended"):
                rows = at_lead_time[at_lead_time["rule_key"] == rule]
                weight = rows["n_weeks"] / sum(WEEKS.values())
                yearly = rows["average_stock_gbp"] * (1 - margin) * holding * weight
                yearly += rows["lost_sales_gbp"] * margin * YEAR / sum(WEEKS.values())
                cost[rule] = yearly.groupby(rows["cover"]).sum().min()
            records.append(
                {
                    "gross_margin": margin,
                    "holding_cost": holding,
                    "saving_gbp": cost["simple"] - cost["recommended"],
                    "saving_share": 1 - cost["recommended"] / cost["simple"],
                }
            )
    return pd.DataFrame(records)


def run() -> dict:
    started = time.time()
    assumptions = Assumptions()
    with ProcessPoolExecutor(max_workers=2) as pool:
        # Customers and stock do not need each other, so they run side by side.
        customers_job = pool.submit(score_customers, load_order_days())
        demand, lines = load_demand(), load_regular_lines()
        table_job = pool.submit(replay_table, demand)
        levers, facts, year, results, judge = lever_table(demand, lines, assumptions)
        covers = {name: COVERS[year[name].choice["first"][0]] for name in ("simple", "recommended")}
        path_job = pool.submit(weekly_path, demand, covers)
        grid = setting_grid(demand, judge)
        replays, path = table_job.result(), path_job.result()
        state, history, customer_metrics = customers_job.result()

    targets = targets_for_next_order(demand, covers)
    policy = product_policy(demand, results, year, judge)
    sensitivity = assumption_grid(replays)
    for name, table in {
        "policy_replay": replays,
        "policy_week": path,
        "lever_saving": levers,
        "product_policy": policy,
        "stock_target": targets,
        "customer_state": state,
        "call_backtest": history,
        "assumption_grid": sensitivity,
    }.items():
        write_output(name, table)

    # Every number quoted in the README and the executive report comes from this file.
    simple, recommended = year["simple"], year["recommended"]
    total, low, high = saving(simple, recommended)
    quoted = levers.set_index("lever_key").loc["quote_bulk", "saving_gbp"]
    bulk_sales = sum(
        demand.bulk[managed_products(demand, start)][:, start:end].sum(axis=1)
        @ demand.price[managed_products(demand, start)]
        for start, end in HALVES.values()
    )
    bulk_margin = bulk_sales * YEAR / sum(WEEKS.values()) * GROSS_MARGIN
    call_test = customer_metrics["call_test"]
    call_test["names_needed_for_15_points"] = customers.names_needed(call_test["base_return_share"], 0.15)
    call_test["months_needed"] = call_test["names_needed_for_15_points"] / call_test["new_names_per_month"]
    price = targets["average_price_gbp"]
    metrics = {
        "assumptions": {
            "gross_margin": GROSS_MARGIN,
            "holding_cost": HOLDING_COST,
            "lead_time_weeks": LEAD_TIME,
        },
        "stock": facts
        | {
            "covers": covers,
            "simple": {
                "yearly_cost_gbp": simple.cost,
                "average_stock_gbp": simple.stock,
                "stock_at_cost_gbp": simple.stock * (1 - GROSS_MARGIN),
                "lost_share": simple.lost_share,
            },
            "recommended": {
                "yearly_cost_gbp": recommended.cost,
                "average_stock_gbp": recommended.stock,
                "stock_at_cost_gbp": recommended.stock * (1 - GROSS_MARGIN),
                "lost_share": recommended.lost_share,
            },
            "saving_gbp": total,
            "saving_low_gbp": low,
            "saving_high_gbp": high,
            "saving_share": total / simple.cost,
            "saving_blind_gbp": year["blind_simple"].cost - judge.other_half(results["recommended"]).cost,
            "levers": levers.set_index("lever_key").to_dict("index"),
            "bulk": {
                "sales_per_year_gbp": float(bulk_sales * YEAR / sum(WEEKS.values())),
                "break_even_acceptance": float(1 - quoted / bulk_margin),
            },
            "forecast_settings": grid,
            "assumption_grid": sensitivity.to_dict("records"),
        },
        "next_order": {
            "n_products": len(targets),
            "simple_target_gbp": float((targets["simple_target_units"] * price).sum()),
            "recommended_target_gbp": float((targets["target_units"] * price).sum()),
        },
        "customers": customer_metrics,
        "run": {"bootstrap_draws": BOOTSTRAP_DRAWS, "seed": SEED},
    }
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(metrics, indent=2, default=float).replace("NaN", "null")
    METRICS.write_text(text + "\n", encoding="utf-8")
    print(f"done in {time.time() - started:.1f}s, metrics in {METRICS}")
    return metrics
