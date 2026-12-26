"""Season from last year: for the stock rule, and as a clock for the customer model."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from .config import FIRST_WEEK, YEAR


def smooth(weekly_total: np.ndarray) -> np.ndarray:
    """Average of three weeks. A week in which the shop is closed stays at zero."""
    padded = np.r_[weekly_total[:1], weekly_total, weekly_total[-1:]]
    return np.where(weekly_total > 0, np.convolve(padded, np.ones(3) / 3, "valid"), 0.0)


def season_index(weekly_total: np.ndarray, weeks: np.ndarray, power: float = 1.0) -> np.ndarray:
    """Demand level of each week in the year before, relative to an average open week.

    Weeks in the first year have no year before, so they use themselves. For every later week only
    data from a year earlier is used: the index never looks ahead.
    """
    smoothed = smooth(weekly_total)
    average = smoothed[:YEAR][smoothed[:YEAR] > 0].mean()
    source = np.where(weeks >= YEAR, weeks - YEAR, weeks)
    level = smoothed[source] / average
    return np.where(level > 0, level**power, 0.0)


class SeasonalClock:
    """A clock that runs fast in busy weeks and slowly in quiet ones.

    Three silent weeks in January mean little, three silent weeks in October mean a lot. The standard
    BG/NBD model treats both the same. Measured on this clock, time passes in proportion to the orders
    the whole shop receives. Future weeks repeat the week one year before.
    """

    def __init__(self, orders_per_week: np.ndarray, today: date, future_weeks: int = 40):
        week = (today - FIRST_WEEK).days // 7
        if week < YEAR:
            raise ValueError("the clock needs one full year before today")
        past = orders_per_week[:week].astype(float)
        intensity = np.r_[smooth(past), past[week - YEAR : week - YEAR + future_weeks]]
        intensity /= past[-YEAR:].mean()
        self._elapsed = np.r_[0.0, np.cumsum(np.repeat(intensity / 7, 7))]

    def __call__(self, days: pd.Series | date) -> np.ndarray | float:
        """Clock time in weeks at the start of each day."""
        start = pd.Timestamp(FIRST_WEEK)
        if isinstance(days, pd.Series):
            return self._elapsed[(days - start).dt.days.to_numpy(int)]
        return float(self._elapsed[(pd.Timestamp(days) - start).days])
