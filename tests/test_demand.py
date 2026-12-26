from __future__ import annotations

import numpy as np
import pytest
from conftest import make_demand

from clv_inventory.demand import expected_units, forecast_error, managed_products


def test_without_season_the_average_repeats():
    units = np.tile(np.arange(60.0), (2, 1))
    assert expected_units(units, 40, 5) == pytest.approx(np.full(2, np.arange(28, 40).mean() * 5))


def test_with_season_a_pure_seasonal_pattern_is_forecast_exactly():
    year = np.repeat([1.0, 2.0, 4.0, 1.0], 13)
    units = np.outer([10.0, 30.0], np.r_[year, year])
    # In week 80 the season is about to double. The average of the past knows nothing about it.
    week = 52 + 26 - 2
    truth = units[:, week : week + 5].sum(axis=1)
    followed, ignored = expected_units(units, week, 5, 1.0), expected_units(units, week, 5, 0.0)
    assert np.all(np.abs(followed - truth) < 0.15 * np.abs(ignored - truth))


def test_forecasts_never_look_ahead(shop):
    changed = shop.regular.copy()
    changed[:, 70:] = 999
    for season in (0.0, 1.0):
        assert expected_units(shop.regular, 70, 5, season) == pytest.approx(
            expected_units(changed, 70, 5, season)
        )
        assert forecast_error(shop.regular, 70, 5, season) == pytest.approx(
            forecast_error(changed, 70, 5, season)
        )


def test_error_is_zero_for_constant_demand():
    assert forecast_error(np.full((3, 80), 7.0), 70, 5, 0.0) == pytest.approx(np.zeros(3))


def test_only_products_with_enough_history_are_steered():
    regular = np.ones((3, 105))
    regular[1, 40:54] = 0  # sold in 12 of the last 26 weeks
    regular[2, 36:54] = 0  # sold in 8 of them
    demand = make_demand(regular)
    demand.first_week[0] = 40  # too young
    assert managed_products(demand, 54).tolist() == [False, True, False]
