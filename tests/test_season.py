from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from clv_inventory.config import FIRST_WEEK
from clv_inventory.season import SeasonalClock, season_index, smooth


def test_a_closed_week_stays_closed():
    weekly = np.array([10.0, 10, 0, 10, 10])
    assert smooth(weekly)[2] == 0
    assert np.all(smooth(weekly)[[0, 1, 3, 4]] > 0)


def test_season_never_looks_ahead():
    rng = np.random.default_rng(0)
    weekly = rng.uniform(50, 150, 104)
    changed = weekly.copy()
    changed[70:] *= 5
    weeks = np.arange(60, 80)
    # The index of weeks 60 to 79 may only use weeks 8 to 27, one year before.
    assert season_index(weekly, weeks) == pytest.approx(season_index(changed, weeks))


def test_power_zero_ignores_the_season_and_one_follows_it():
    weekly = np.tile(np.r_[np.full(26, 50.0), np.full(26, 150.0)], 2)
    assert season_index(weekly, np.array([65, 90]), 0.0) == pytest.approx([1, 1])
    # Smoothing blurs the two weeks where the seasons meet, so the average is off by under 1%.
    assert season_index(weekly, np.array([65, 90]), 1.0) == pytest.approx([0.5, 1.5], rel=0.01)


def clock_for(orders: np.ndarray) -> tuple[SeasonalClock, date]:
    today = FIRST_WEEK + timedelta(weeks=len(orders))
    return SeasonalClock(orders, today), today


def test_steady_orders_give_the_calendar_back():
    clock, today = clock_for(np.full(60, 100.0))
    assert clock(today) == pytest.approx(60)
    assert clock(today + timedelta(weeks=26)) - clock(today) == pytest.approx(26)


def test_the_clock_runs_faster_in_busy_weeks():
    clock, _ = clock_for(np.r_[np.full(30, 50.0), np.full(30, 150.0)])
    quiet = clock(FIRST_WEEK + timedelta(weeks=20)) - clock(FIRST_WEEK + timedelta(weeks=10))
    busy = clock(FIRST_WEEK + timedelta(weeks=50)) - clock(FIRST_WEEK + timedelta(weeks=40))
    assert busy == pytest.approx(3 * quiet)


def test_the_clock_reads_whole_columns():
    clock, _ = clock_for(np.full(60, 100.0))
    days = pd.Series(pd.to_datetime([FIRST_WEEK, FIRST_WEEK + timedelta(days=7)]))
    assert clock(days) == pytest.approx([0, 1])


def test_the_clock_needs_a_full_year():
    with pytest.raises(ValueError, match="full year"):
        clock_for(np.full(40, 100.0))
