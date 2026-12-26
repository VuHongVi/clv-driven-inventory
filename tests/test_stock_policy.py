from __future__ import annotations

import numpy as np
import pytest
from conftest import make_demand

from clv_inventory.config import COVERS, HALVES
from clv_inventory.demand import managed_products
from clv_inventory.stock_policy import (
    Assumptions,
    Judge,
    Rule,
    replay,
    saving,
    serve_key_customers_first,
    simulate,
    stock_targets,
    week_by_week,
)


def everything(demand) -> Judge:
    managed = [managed_products(demand, start) for start, _ in HALVES.values()]
    return Judge(managed[0] | managed[1], Assumptions(), draws=200)


def test_steady_demand_needs_one_cover_and_loses_nothing():
    units = np.full((1, 40), 10.0)
    targets = np.multiply.outer([1.0, 0.8], np.full((1, 40), 50.0))
    stock, lost = simulate(units, targets, lead_time=4, warm_up=10)
    assert lost[0, 0] == pytest.approx(0)
    assert lost[1, 0] == pytest.approx(30 * 2)  # a fifth of the demand is never ordered in time
    assert stock[0, 0] == pytest.approx(5)  # 10 units arrive, 0 are left at the end of the week


def test_no_unit_appears_or_disappears():
    rng = np.random.default_rng(2)
    units, lead_time = rng.poisson(20, (5, 60)).astype(float), 3
    targets = rng.uniform(40, 160, (1, 5, 60))
    on_hand, orders, served_total = targets[0, :, 0].copy(), [np.zeros(5)] * lead_time, np.zeros(5)
    ordered = on_hand.copy()
    for week, (stock, lost) in enumerate(week_by_week(units, targets, lead_time)):
        served = units[:, week] - lost[0]
        assert np.all(served <= units[:, week] + 1e-9)
        assert np.all(lost >= 0)
        on_hand = on_hand + orders[0]
        new_order = np.maximum(targets[0, :, week] - on_hand - sum(orders[1:]), 0)
        orders = [*orders[1:], new_order]
        assert stock[0] == pytest.approx(on_hand - served / 2)
        ordered, served_total, on_hand = ordered + new_order, served_total + served, on_hand - served
    assert ordered == pytest.approx(served_total + on_hand + sum(orders))


def test_a_shorter_lead_time_needs_less_stock_for_the_same_service():
    rng = np.random.default_rng(4)
    units = rng.poisson(20, (50, 80)).astype(float)
    lost, stock = {}, {}
    for lead_time in (1, 6):
        targets = np.full((1, 50, 80), 20.0 * (lead_time + 1) * 1.3)
        s, miss = simulate(units, targets, lead_time, 20)
        stock[lead_time], lost[lead_time] = s.sum(), miss.sum()
    assert stock[1] < stock[6]


def test_targets_never_look_ahead(shop):
    changed = shop.regular.copy()
    changed[:, 90:] = 999
    for rule in (Rule(True), Rule(True, 1.0), Rule(True, 1.0, safety_from_error=True)):
        weeks = range(80, 91)
        assert stock_targets(shop.regular, rule, weeks) == pytest.approx(stock_targets(changed, rule, weeks))


def test_a_rule_saves_nothing_against_itself(shop):
    judge, result = everything(shop), replay(shop, Rule())
    assert saving(judge.whole_year(result), judge.whole_year(result)) == (0, 0, 0)


def test_season_and_quoting_pay_in_a_shop_built_for_them(shop):
    judge = everything(shop)
    simple, quoted, both = (replay(shop, rule) for rule in (Rule(), Rule(True), Rule(True, 1.0)))
    assert judge.whole_year(simple).cost > judge.whole_year(quoted).cost > judge.whole_year(both).cost
    amount, low, high = saving(judge.whole_year(simple), judge.whole_year(both))
    assert 0 < low < amount < high


def test_whole_year_is_the_kindest_judge(shop):
    judge, result = everything(shop), replay(shop, Rule())
    assert judge.whole_year(result).cost <= judge.other_half(result).cost


def test_sizes_are_learned_on_the_other_half(shop):
    """If one half-year wants a small cover, the other half must be judged with exactly that one."""
    judge, result = everything(shop), replay(shop, Rule())
    choice = judge.other_half(result).choice
    for half, teacher in (("first", "second"), ("second", "first")):
        cost = result[teacher].yearly_cost(judge.assumptions).sum(axis=1)
        assert set(choice[half]) == {int(cost.argmin())}


def test_one_segment_equals_no_segments(shop):
    judge, result = everything(shop), replay(shop, Rule(True))
    same = {half: np.zeros(len(shop.products), dtype=int) for half in HALVES}
    assert judge.other_half(result, same).cost == pytest.approx(judge.other_half(result).cost)


def test_products_unknown_to_the_other_half_get_the_common_size():
    rng = np.random.default_rng(9)
    demand = make_demand(rng.poisson(15, (30, 105)))
    demand.first_week[:10] = 40  # these can only be steered in the second half-year
    judge, result = everything(demand), replay(demand, Rule())
    choice = judge.own_size_per_product(result).choice["second"]
    common = int(result["first"].yearly_cost(judge.assumptions).sum(axis=1).argmin())
    assert set(choice[:10]) == {common}


def test_without_a_reserve_both_simulators_agree(shop):
    weeks = range(75, 105)
    targets = stock_targets(shop.regular, Rule(True, 1.0), weeks)[[COVERS.index(2.2)]]
    key = np.floor(shop.regular / 3)[:, weeks]
    stock, lost = simulate(shop.regular[:, weeks], targets, 4, 5)
    s, lost_key, lost_other = serve_key_customers_first(
        key, shop.regular[:, weeks] - key, targets[0], np.zeros_like(targets[0]), 4, 5
    )
    assert s == pytest.approx(stock[0])
    assert lost_key + lost_other == pytest.approx(lost[0])


def test_a_reserve_protects_key_customers_at_the_expense_of_others(shop):
    weeks = range(75, 105)
    target = stock_targets(shop.regular, Rule(True, 1.0), weeks)[COVERS.index(1.4)]
    key = np.floor(shop.regular / 3)[:, weeks]
    other = shop.regular[:, weeks] - key
    without = serve_key_customers_first(key, other, target, np.zeros_like(target), 4, 5)
    with_reserve = serve_key_customers_first(key, other, target, np.full_like(target, 15.0), 4, 5)
    assert with_reserve[1].sum() < without[1].sum()
    assert with_reserve[2].sum() > without[2].sum()
