"""The numbers in the README, its figure and the executive report must be the ones in results/metrics.json.

Run:  python ci/check_docs.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEVERS_IN_README = [
    "quote_bulk",
    "follow_season",
    "faster_supply",
    "one_service_level",
    "textbook_service_levels",
    "cover_per_abc_class",
    "cover_per_customer_value",
    "cover_per_product",
]


def gbp(value: float, digits: int = -3) -> str:
    """Pounds rounded to thousands or hundreds, with the sign the documents use."""
    return f"{'−' if value < 0 else ''}£{abs(round(value, digits)):,.0f}"


def expected_phrases(m: dict) -> dict[str, list[str]]:
    stock, order, customers = m["stock"], m["next_order"], m["customers"]
    levers, simple, new = stock["levers"], stock["simple"], stock["recommended"]
    calls, past, trial = customers["call_list"], customers["backtest"], customers["call_test"]
    grid = [case["saving_gbp"] for case in stock["assumption_grid"]]
    shared = [
        gbp(stock["saving_gbp"]),
        f"{gbp(stock['saving_low_gbp'])} to {gbp(stock['saving_high_gbp'])}",
        gbp(simple["stock_at_cost_gbp"] - new["stock_at_cost_gbp"]),
        f"{gbp(min(grid))} to {gbp(max(grid))}",
        gbp(levers["quote_bulk"]["saving_gbp"], -2),
        gbp(levers["follow_season"]["saving_gbp"], -2),
        gbp(levers["faster_supply"]["saving_gbp"], -2),
        f"least {stock['bulk']['break_even_acceptance']:.0%} of the",
        f"£{order['recommended_target_gbp'] / 1e6:.2f}M",
        f"£{order['simple_target_gbp'] / 1e6:.2f}M",
        f"{order['n_products']:,} products",
        f"{calls['n_customers']}",
        gbp(calls["sales_at_risk_gbp"]),
        f"{past['gone_share_listed']:.0%} of the customers on",
        f"against {past['gone_share_others']:.0%} of the other key customers",
        f"{trial['names_needed_for_15_points']} names",
        f"{trial['months_needed']:.0f} months",
    ]
    readme = [
        f"{stock['saving_share']:.0%} less",
        f"from {simple['lost_share']:.1%} to {new['lost_share']:.1%}",
        gbp(-levers["reserve_for_key_customers"]["saving_gbp"]),
        *(
            f"{gbp(levers[k]['saving_gbp'], -2)} | "
            f"{gbp(levers[k]['saving_low_gbp'], -2)} to {gbp(levers[k]['saving_high_gbp'], -2)}"
            for k in LEVERS_IN_README
        ),
        f"{1 - past['orders_ratio_plain'][0]:.0%} too few to "
        f"{past['orders_ratio_plain'][1] - 1:.0%} too many",
        f"steady {past['orders_ratio_seasonal'][0] - 1:.0%} to {past['orders_ratio_seasonal'][1] - 1:.0%}",
        f"{past['dates_clock_beats_plain']} of {past['n_dates']} dates",
        f"{past['top_decile_model']:.0%} of future sales",
    ]
    report = [
        f"{gbp(simple['yearly_cost_gbp'])} | {gbp(new['yearly_cost_gbp'])}",
        f"{gbp(simple['stock_at_cost_gbp'])} | {gbp(new['stock_at_cost_gbp'])}",
        f"{simple['lost_share']:.1%} | {new['lost_share']:.1%}",
        f"{stock['covers']['simple']} times",
        f"{gbp(stock['reserve']['protected_key_sales_gbp'])} of their sales",
        f"{gbp(stock['reserve']['lost_other_sales_gbp'])} of other sales",
        f"{stock['reserve']['break_even_value_ratio']:.1f} pounds",
        f"{customers['n_key']} customers bring {customers['key_share_of_sales']:.0%}",
        gbp(stock["bulk"]["sales_per_year_gbp"]),
    ]
    figure = [f"Backtest on {past['n_dates']} dates"]
    return {
        "README.md": shared + readme,
        "docs/executive_report.md": shared + report,
        "docs/images/pipeline_dark.svg": figure,
        "docs/images/pipeline_light.svg": figure,
    }


def main() -> None:
    metrics = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    missing = [
        f"{name}: {phrase}"
        for name, phrases in expected_phrases(metrics).items()
        for phrase in phrases
        if phrase not in (ROOT / name).read_text(encoding="utf-8")
    ]
    if missing:
        sys.exit("Numbers in the documents that do not match results/metrics.json:\n" + "\n".join(missing))
    print("The documents match results/metrics.json")


if __name__ == "__main__":
    main()
