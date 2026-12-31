"""The numbers in the README, its figure and the executive report must be the ones in results/.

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


def range_gbp(case: dict) -> str:
    return f"{gbp(case['saving_gbp'])} | {gbp(case['saving_low_gbp'])} to {gbp(case['saving_high_gbp'])}"


def expected_conditions(r: dict) -> tuple[list[str], list[str]]:
    """What has to stand next to the headline: in the README and the executive report, and in the README."""
    example, twice, priced = r["example_order"], r["billed_twice"], r["bulk_at_invoiced_price"]
    if example["n_credit_notes"] or example["n_later_orders"]:
        sys.exit("The bulk order used as an example was credited or repeated. Choose another one.")
    shared = [
        *(f"{case['accepted_share']:.0%} | {range_gbp(case)}" for case in r["by_acceptance"]),
        f"nobody has to wait | {range_gbp(r['season_rule_alone'])}",
        f"about {r['bulk_rule_pays_from_share']:.0%} acceptance",
        f"Ten customers place {r['bulk_buyers']['share_of_ten']:.0%} of all bulk sales",
        f"among the {r['bulk_buyers']['lowest_sales_rank_of_ten']} largest customers",
        f"{example['units']} cat bowls, {example['normal_weeks']:.0f} normal weeks of sales",
        f"from {example['simple_level_that_monday']:.0f} bowls to {example['simple_level_next_monday']:,.0f}",
        f"{gbp(r['call_list']['at_risk_after_credits_gbp'])} of yearly sales",
    ]
    readme = [
        f"{twice['n_lines']} order lines",
        f"{gbp(twice['saving_gbp'], 0)} instead of",
        f"credit notes of the same year it is {gbp(r['call_list']['at_risk_after_credits_gbp'], 0)}",
        f"{1 - priced['bulk_sales_as_invoiced_gbp'] / priced['bulk_sales_at_average_price_gbp']:.0%} less",
        f"{gbp(priced['saving_if_all_accept_gbp'])} if every buyer accepts and "
        f"{gbp(priced['saving_if_half_accept_gbp'])} if half do",
    ]
    return shared, readme


def expected_phrases(m: dict, r: dict) -> dict[str, list[str]]:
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
    conditions, conditions_readme = expected_conditions(r)
    return {
        "README.md": shared + readme + conditions + conditions_readme,
        "docs/executive_report.md": shared + report + conditions,
        "docs/images/pipeline_dark.svg": figure,
        "docs/images/pipeline_light.svg": figure,
    }


def main() -> None:
    metrics, robustness = (
        json.loads((ROOT / "results" / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("metrics", "robustness")
    )
    missing = [
        f"{name}: {phrase}"
        for name, phrases in expected_phrases(metrics, robustness).items()
        for phrase in phrases
        if phrase not in (ROOT / name).read_text(encoding="utf-8")
    ]
    if missing:
        sys.exit("Numbers in the documents that do not match results/:\n" + "\n".join(missing))
    print("The documents match results/metrics.json and results/robustness.json")


if __name__ == "__main__":
    main()
