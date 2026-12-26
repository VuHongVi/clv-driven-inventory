"""Expected demand per product, from recent sales alone or together with last year's season."""

from __future__ import annotations

import numpy as np

from .config import HISTORY_WEEKS, LEVEL_WEEKS, MIN_SELLING_WEEKS, YEAR
from .data import Demand
from .season import season_index


def expected_units(
    units: np.ndarray, week: int, horizon: int, season: float = 0.0, level_weeks: int = LEVEL_WEEKS
) -> np.ndarray:
    """Units expected in the `horizon` weeks from `week` on. Only weeks before `week` are used.

    `season` is the weight of last year's season: 0 repeats the recent average, 1 follows it fully.
    """
    recent = np.arange(week - level_weeks, week)
    sold = units[:, recent].sum(axis=1)
    if season == 0 or week < YEAR:  # without a year of history there is no season to follow
        return sold / level_weeks * horizon
    total = units[:, :week].sum(axis=0)
    ahead = np.arange(week, week + horizon)
    return sold / season_index(total, recent, season).sum() * season_index(total, ahead, season).sum()


def forecast_error(units: np.ndarray, week: int, horizon: int, season: float) -> np.ndarray:
    """Typical error (root mean square) of the forecasts made over the half-year before `week`."""
    squared = [
        (units[:, start : start + horizon].sum(axis=1) - expected_units(units, start, horizon, season)) ** 2
        for start in range(week - HISTORY_WEEKS - horizon + 1, week - horizon + 1)
    ]
    return np.sqrt(np.mean(squared, axis=0))


def managed_products(demand: Demand, week: int) -> np.ndarray:
    """Products with half a year of history that sold in at least 10 of the 26 weeks before `week`."""
    selling_weeks = (demand.regular[:, week - HISTORY_WEEKS : week] > 0).sum(axis=1)
    return (demand.first_week <= week - HISTORY_WEEKS) & (selling_weeks >= MIN_SELLING_WEEKS)
