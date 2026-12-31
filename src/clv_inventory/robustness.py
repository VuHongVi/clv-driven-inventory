"""What is left of the saving when an assumption behind it does not hold?

Run:  python -m clv_inventory.robustness

The headline counts on every bulk customer accepting a delivery date. This file prices the cases in which
they do not. It also checks what a careful reader would ask next: orders that were credited and billed
again, bulk orders sold below the usual price, and credit notes of the customers on the call list.
The results go to results/robustness.json, and ci/check_docs.py compares the documents with it.
"""

from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from .config import COVERS, FIRST_WEEK, GROSS_MARGIN, HALVES, HOLDING_COST, ROOT, YEAR
from .data import Demand, load_demand, query
from .demand import managed_products
from .pipeline import QUOTED, RECOMMENDED, SIMPLE
from .stock_policy import (
    WEEKS,
    Assumptions,
    Judge,
    Rule,
    Verdict,
    replay,
    saving,
    stock_targets,
    week_by_week,
)

RESULT = ROOT / "results" / "robustness.json"
SEASON_ONLY = Rule(season=1.0)  # bulk orders are served from the shelf, as under the simple rule
ACCEPTED_SHARES = [1.0, 0.8, 0.6, 0.5, 0.4]  # of bulk sales
EXAMPLE_ORDER = "2010-2011/202154"  # the bulk order that the README and the executive report describe


def week_of(column: str) -> str:
    """SQL for the number of the week that a day falls in."""
    return f"date_diff('week', date '{FIRST_WEEK}', {column})"


def judge_for(demand: Demand) -> Judge:
    managed = [managed_products(demand, start) for start, _ in HALVES.values()]
    return Judge(managed[0] | managed[1], Assumptions())


def amounts(values: tuple[float, float, float]) -> dict[str, float]:
    return dict(zip(("saving_gbp", "saving_low_gbp", "saving_high_gbp"), map(float, values), strict=True))


def yearly_bulk_sales(demand: Demand, price: np.ndarray) -> np.ndarray:
    """Bulk sales per product and year, while a rule steers the product. `price` is products x weeks."""
    sales = np.zeros(len(demand.products))
    for start, end in HALVES.values():
        weeks = slice(start, end)
        sales += (demand.bulk[:, weeks] * price[:, weeks]).sum(axis=1) * managed_products(demand, start)
    return sales * YEAR / sum(WEEKS.values())


def by_acceptance(judge: Judge, simple: Verdict, new: Verdict, bulk_sales: np.ndarray) -> list[dict]:
    """Saving of both rule changes when only a part of the bulk sales waits. The rest is lost."""
    margin = bulk_sales[judge.managed] * GROSS_MARGIN
    cases = []
    for accepted in ACCEPTED_SHARES:
        refused = replace(
            new,
            cost=new.cost + (1 - accepted) * margin.sum(),
            cost_draws=new.cost_draws + (1 - accepted) * (judge.weights @ margin),
        )
        cases.append({"accepted_share": accepted} | amounts(saving(simple, refused)))
    return cases


def rebilled_lines() -> pd.DataFrame:
    """Sales that were invoiced twice: a credit note cancels an earlier sale in full, and the same
    customer gets the same quantity of the same product on a new invoice within three days."""
    return query(
        f"""
        select distinct sale.line_id, sale.product_key, sale.customer_key, sale.units, sale.sales_gbp,
            sale.is_bulk_order, {week_of("sale.date_day")} as week
        from marts.fct_order_line as sale
        inner join marts.fct_return_line as credit
            on sale.customer_key = credit.customer_key
            and sale.product_key = credit.product_key
            and sale.units = credit.units
            and sale.date_day between credit.date_day - 1 and credit.date_day + 3
        where sale.customer_key <> 'unknown'
            and exists (
                select 1 from marts.fct_order_line as earlier
                where earlier.customer_key = credit.customer_key
                    and earlier.product_key = credit.product_key
                    and earlier.units = credit.units
                    and earlier.date_day < credit.date_day - 1
            )
        order by sale.line_id
        """
    )


def without(demand: Demand, lines: pd.DataFrame) -> Demand:
    """The same demand without these order lines."""
    regular, bulk = demand.regular.copy(), demand.bulk.copy()
    known = lines[lines["week"] < demand.n_weeks]
    for matrix, part in ((bulk, known[known["is_bulk_order"]]), (regular, known[~known["is_bulk_order"]])):
        row = np.searchsorted(demand.products, part["product_key"].to_numpy(str))
        np.subtract.at(matrix, (row, part["week"].to_numpy(int)), part["units"].to_numpy(float))
    return replace(demand, regular=regular, bulk=bulk)


def invoiced_bulk_price(demand: Demand) -> np.ndarray:
    """Price paid for bulk units, products x weeks. The replay values every unit at the average price."""
    table = query(
        f"""
        select product_key, {week_of("week_start_date")} as week,
            bulk_sales_gbp / bulk_units as price
        from marts.fct_product_week
        where bulk_units > 0
        """
    )
    price = np.zeros_like(demand.bulk)
    row = np.searchsorted(demand.products, table["product_key"].to_numpy(str))
    price[row, table["week"].to_numpy(int)] = table["price"]
    return price


def simple_cost_at_invoiced_price(demand: Demand, invoiced: np.ndarray) -> float:
    """Yearly cost of the simple rule when a lost bulk unit costs what was invoiced minus its purchase.

    Bulk and regular orders of one week share an empty shelf in proportion to their size.
    """
    average = demand.price[:, None]
    share = np.divide(demand.bulk, demand.total, out=np.zeros_like(demand.bulk), where=demand.total > 0)
    margin = GROSS_MARGIN * average * (1 - share) + (invoiced - (1 - GROSS_MARGIN) * average) * share
    cost, n_weeks = np.zeros(len(COVERS)), sum(WEEKS.values())
    for start, end in HALVES.values():
        rows = np.flatnonzero(managed_products(demand, start))
        weeks = range(start - SIMPLE.lead_time - 1, end)
        targets = stock_targets(demand.total, SIMPLE, weeks)[:, rows]
        outcome = week_by_week(demand.total[rows][:, weeks], targets, SIMPLE.lead_time)
        for week, (stock, lost) in zip(weeks, outcome, strict=True):
            if week >= start:
                cost += stock @ demand.price[rows] * (1 - GROSS_MARGIN) * HOLDING_COST / n_weeks
                cost += lost @ margin[rows, week] * YEAR / n_weeks
    return float(cost.min())


def bulk_buyers() -> dict:
    """How few customers would have to say yes? Bulk sales of the replayed year, by customer."""
    first, last = HALVES["first"][0], HALVES["second"][1] - 1
    table = query(
        f"""
        with bulk as (
            select customer_key, sum(sales_gbp) as bulk_gbp
            from marts.fct_order_line
            where is_bulk_order and {week_of("date_day")} between {first} and {last}
            group by customer_key
        ),
        customer as (
            select customer_key, rank() over (order by sales_last_52w_gbp desc) as sales_rank
            from marts.fct_customer_state
        )
        select customer_key, bulk_gbp, bulk_gbp / sum(bulk_gbp) over () as share, sales_rank
        from bulk
        left join customer using (customer_key)
        order by bulk_gbp desc
        """
    )
    known = table[table["customer_key"] != "unknown"]
    ten = known.head(10)
    return {
        "n_customers": len(known),
        "share_of_ten": float(ten["share"].sum()),
        "lowest_sales_rank_of_ten": int(ten["sales_rank"].max()),
    }


def call_list_after_credits() -> dict:
    """Sales at risk on the call list, before and after the credit notes of the last 52 weeks."""
    return (
        query(
            """
            with credit as (
                select customer_key, sum(returned_gbp) as credited_gbp
                from marts.fct_return_line
                where date_day > (select max(date_day) from marts.fct_order_line) - 364
                group by customer_key
            )
            select
                sum(sales_last_52w_gbp) as sales_gbp,
                sum(coalesce(credited_gbp, 0)) as credited_gbp,
                sum(sales_at_risk_gbp) as at_risk_before_credits_gbp,
                sum((1 - p_active) * greatest(sales_last_52w_gbp - coalesce(credited_gbp, 0), 0))
                    as at_risk_after_credits_gbp
            from marts.fct_customer_state
            left join credit using (customer_key)
            where is_on_call_list
            """
        )
        .iloc[0]
        .to_dict()
    )


def example_order(demand: Demand, cover: float) -> dict:
    """The bulk order in the documents: was it real, and what does the simple rule make of it?"""
    order = query(
        f"""
        select sale.product_key, sale.units, sale.units / bulk.normal_weekly_units as normal_weeks,
            {week_of("sale.date_day")} as week,
            (
                select count(*) from marts.fct_return_line as credit
                where credit.customer_key = sale.customer_key and credit.product_key = sale.product_key
            ) as n_credit_notes,
            (
                select count(*) from marts.fct_order_line as later
                where later.customer_key = sale.customer_key and later.product_key = sale.product_key
                    and later.date_day > sale.date_day
            ) as n_later_orders
        from marts.fct_order_line as sale
        inner join intermediate.int_sale_line__bulk as bulk using (line_id)
        where sale.line_id = '{EXAMPLE_ORDER}'
        """
    ).iloc[0]
    row, week = np.searchsorted(demand.products, order["product_key"]), int(order["week"])
    level = stock_targets(demand.total, SIMPLE, range(week, week + 2))[COVERS.index(cover), row]
    return {
        "units": int(order["units"]),
        "normal_weeks": float(order["normal_weeks"]),
        "n_credit_notes": int(order["n_credit_notes"]),
        "n_later_orders": int(order["n_later_orders"]),
        "simple_level_that_monday": float(level[0]),
        "simple_level_next_monday": float(level[1]),
    }


def run() -> dict:
    demand = load_demand()
    judge = judge_for(demand)
    simple, quoted, new, season = (
        judge.whole_year(replay(demand, rule)) for rule in (SIMPLE, QUOTED, RECOMMENDED, SEASON_ONLY)
    )
    bulk_sales = yearly_bulk_sales(demand, np.repeat(demand.price[:, None], demand.n_weeks, axis=1))

    twice = rebilled_lines()
    cleaned = without(demand, twice)
    cleaned_judge = judge_for(cleaned)
    billed_once = saving(*(cleaned_judge.whole_year(replay(cleaned, rule)) for rule in (SIMPLE, RECOMMENDED)))

    price = invoiced_bulk_price(demand)
    invoiced_sales = yearly_bulk_sales(demand, price).sum()
    invoiced_margin = invoiced_sales - (1 - GROSS_MARGIN) * bulk_sales.sum()
    invoiced_saving = simple_cost_at_invoiced_price(demand, price) - new.cost

    results = {
        "by_acceptance": by_acceptance(judge, simple, new, bulk_sales),
        "bulk_rule_pays_from_share": float(1 - (simple.cost - quoted.cost) / bulk_sales.sum() / GROSS_MARGIN),
        "season_rule_alone": amounts(saving(simple, season)),
        "bulk_buyers": bulk_buyers(),
        "billed_twice": {
            "n_lines": len(twice),
            "n_customers": int(twice["customer_key"].nunique()),
            "sales_gbp": float(twice["sales_gbp"].sum()),
        }
        | amounts(billed_once),
        "bulk_at_invoiced_price": {
            "bulk_sales_at_average_price_gbp": float(bulk_sales.sum()),
            "bulk_sales_as_invoiced_gbp": float(invoiced_sales),
            "saving_if_all_accept_gbp": float(invoiced_saving),
            "saving_if_half_accept_gbp": float(invoiced_saving - invoiced_margin / 2),
        },
        "call_list": call_list_after_credits(),
        "example_order": example_order(demand, COVERS[simple.choice["first"][0]]),
    }
    RESULT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    run()
