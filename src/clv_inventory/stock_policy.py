"""Replay a year of weekly orders under different stock rules and price the outcome.

Every rule works the same way. Each Monday, order enough to bring stock on hand plus stock on its way
up to a target, for example cover x the demand expected until the next delivery can arrive. Demand
that finds an empty shelf is lost. The rules differ in the forecast, in the orders that are served from
the shelf, and in the lead time.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import numpy as np

from .config import (
    BOOTSTRAP_DRAWS,
    COVERS,
    GROSS_MARGIN,
    HALVES,
    HOLDING_COST,
    LEAD_TIME,
    LEVEL_WEEKS,
    SAFETY_FACTORS,
    SEED,
    YEAR,
)
from .data import Demand
from .demand import expected_units, forecast_error, managed_products

WEEKS = {half: end - start for half, (start, end) in HALVES.items()}
OTHER = {"first": "second", "second": "first"}


@dataclass(frozen=True)
class Assumptions:
    gross_margin: float = GROSS_MARGIN
    holding_cost: float = HOLDING_COST


@dataclass(frozen=True)
class Rule:
    quotes_bulk: bool = False  # bulk orders get a delivery date instead of stock from the shelf
    season: float = 0.0  # weight of last year's season in the forecast
    lead_time: int = LEAD_TIME
    level_weeks: int = LEVEL_WEEKS
    safety_from_error: bool = False  # target = forecast + factor x forecast error, not cover x forecast


@dataclass
class Replay:
    """Outcome of one rule in one half-year: one row per target size tried, one column per product.

    Values are at selling price. Products that no rule can steer yet are zero.
    """

    stock: np.ndarray  # average stock on hand
    lost: np.ndarray  # sales lost during the half-year
    wanted: np.ndarray  # sales wanted during the half-year
    weeks: int

    def yearly_cost(self, assumptions: Assumptions) -> np.ndarray:
        """Cost of holding stock plus margin on lost sales, per year."""
        holding = self.stock * (1 - assumptions.gross_margin) * assumptions.holding_cost
        return holding + self.lost * assumptions.gross_margin * YEAR / self.weeks


def week_by_week(
    units: np.ndarray, targets: np.ndarray, lead_time: int
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Average stock during each week and the units lost in it.

    `units` is products x weeks. `targets` is target sizes x products x weeks.
    """
    on_hand = targets[:, :, 0].copy()
    on_the_way = [np.zeros_like(on_hand) for _ in range(lead_time)]
    for week in range(units.shape[1]):
        on_hand = on_hand + on_the_way.pop(0)
        on_the_way.append(np.maximum(targets[:, :, week] - on_hand - sum(on_the_way), 0))
        served = np.minimum(on_hand, units[:, week])
        yield on_hand - served / 2, units[:, week] - served
        on_hand = on_hand - served


def simulate(
    units: np.ndarray, targets: np.ndarray, lead_time: int, warm_up: int
) -> tuple[np.ndarray, np.ndarray]:
    """Average stock and total lost units after the first `warm_up` weeks."""
    stock = lost = 0.0
    for week, (held, missed) in enumerate(week_by_week(units, targets, lead_time)):
        if week >= warm_up:
            stock, lost = stock + held, lost + missed
    return stock / (units.shape[1] - warm_up), lost


def stock_targets(units: np.ndarray, rule: Rule, weeks: range) -> np.ndarray:
    """Target per target size, product and week, each one known on the Monday of that week."""
    horizon = rule.lead_time + 1  # an order placed today has to last until the next one arrives
    expected = np.stack([expected_units(units, w, horizon, rule.season, rule.level_weeks) for w in weeks], 1)
    if not rule.safety_from_error:
        return np.multiply.outer(COVERS, expected)
    error = np.stack([forecast_error(units, w, horizon, rule.season) for w in weeks], 1)
    return expected + np.multiply.outer(SAFETY_FACTORS, error)


def replay(demand: Demand, rule: Rule) -> dict[str, Replay]:
    """Run one rule through both half-years."""
    units = demand.regular if rule.quotes_bulk else demand.total
    result = {}
    for half, (start, end) in HALVES.items():
        rows = np.flatnonzero(managed_products(demand, start))
        weeks = range(start - rule.lead_time - 1, end)
        # The season is read from the total of all products, also those that no rule steers yet.
        targets = stock_targets(units, rule, weeks)[:, rows]
        stock, lost = simulate(units[rows][:, weeks], targets, rule.lead_time, start - weeks[0])
        full_stock, full_lost = (np.zeros((len(targets), len(demand.products))) for _ in range(2))
        full_stock[:, rows], full_lost[:, rows] = stock * demand.price[rows], lost * demand.price[rows]
        wanted = np.zeros(len(demand.products))
        wanted[rows] = units[rows, start:end].sum(axis=1) * demand.price[rows]
        result[half] = Replay(full_stock, full_lost, wanted, end - start)
    return result


@dataclass
class Verdict:
    """Yearly cost of one rule and the target sizes behind it."""

    cost: float
    cost_draws: np.ndarray
    stock: float  # average stock at selling price
    lost_share: float
    choice: dict[str, np.ndarray] = field(repr=False)  # target size per product, for each half-year


class Judge:
    """Prices rules on the same products and the same bootstrap samples of products.

    Two ways to set the target size, both reported:
    - whole year: every rule gets the one size that was best over the whole year. Nobody can know it
      beforehand, but all rules enjoy the same favour, also the simple one.
    - other half: the size is learned on one half-year and judged on the other.
    """

    def __init__(self, managed: np.ndarray, assumptions: Assumptions, draws: int = BOOTSTRAP_DRAWS):
        self.managed = np.flatnonzero(managed)
        self.assumptions = assumptions
        n = len(self.managed)
        self.weights = np.random.default_rng(SEED).multinomial(n, np.full(n, 1 / n), draws).astype(float)

    def _costs(self, result: dict[str, Replay]) -> dict[str, np.ndarray]:
        total = sum(WEEKS.values())
        return {
            half: r.yearly_cost(self.assumptions)[:, self.managed] * WEEKS[half] / total
            for half, r in result.items()
        }

    def whole_year(self, result: dict[str, Replay]) -> Verdict:
        cost = sum(self._costs(result).values())
        best = int(cost.sum(axis=1).argmin())
        draws = (cost @ self.weights.T).min(axis=0)
        choice = np.full(len(self.managed), best)
        return self._verdict(result, float(cost[best].sum()), draws, {"first": choice, "second": choice})

    def other_half(self, result: dict[str, Replay], segments: dict[str, np.ndarray] | None = None) -> Verdict:
        """One size per segment. `segments` gives the segment of each product in each half-year."""
        costs = self._costs(result)
        segments = {
            half: np.zeros(len(self.managed), dtype=int) if segments is None else segments[half][self.managed]
            for half in costs
        }
        total, draws, choice = 0.0, np.zeros(len(self.weights)), {}
        for half, teacher in OTHER.items():
            overall = costs[teacher].sum(axis=1)
            choice[half] = np.full(len(self.managed), int(overall.argmin()))
            for segment in np.unique(segments[half]):
                here, there = segments[half] == segment, segments[teacher] == segment
                lesson = costs[teacher][:, there]
                if lesson.sum() == 0:  # nothing to learn from: use the size that suits all products
                    lesson, there = costs[teacher], np.ones(len(there), dtype=bool)
                best = int(lesson.sum(axis=1).argmin())
                choice[half][here] = best
                total += costs[half][best, here].sum()
                learned = (lesson @ self.weights[:, there].T).argmin(axis=0)
                judged = costs[half][:, here] @ self.weights[:, here].T
                draws += judged[learned, np.arange(len(draws))]
        return self._verdict(result, float(total), draws, choice)

    def own_size_per_product(self, result: dict[str, Replay]) -> Verdict:
        """Every product gets the size that was best for itself in the other half-year."""
        costs = self._costs(result)
        columns, cost, choice = np.arange(len(self.managed)), np.zeros(len(self.managed)), {}
        for half, teacher in OTHER.items():
            known = costs[teacher].sum(axis=0) > 0
            overall = int(costs[teacher].sum(axis=1).argmin())
            choice[half] = np.where(known, costs[teacher].argmin(axis=0), overall)
            cost += costs[half][choice[half], columns]
        return self._verdict(result, float(cost.sum()), self.weights @ cost, choice)

    def fixed(self, result: dict[str, Replay], choice: dict[str, np.ndarray]) -> Verdict:
        """Sizes that were set beforehand, so there is nothing to learn."""
        costs, columns = self._costs(result), np.arange(len(self.managed))
        choice = {half: size[self.managed] for half, size in choice.items()}
        cost = sum(costs[half][choice[half], columns] for half in costs)
        return self._verdict(result, float(cost.sum()), self.weights @ cost, choice)

    def _verdict(
        self, result: dict[str, Replay], cost: float, draws: np.ndarray, choice: dict[str, np.ndarray]
    ) -> Verdict:
        columns, total = np.arange(len(self.managed)), sum(WEEKS.values())
        stock = lost = wanted = 0.0
        for half, r in result.items():
            stock += r.stock[:, self.managed][choice[half], columns].sum() * WEEKS[half] / total
            lost += r.lost[:, self.managed][choice[half], columns].sum()
            wanted += r.wanted.sum()
        return Verdict(cost, draws, float(stock), float(lost / wanted), choice)


def saving(base: Verdict, other: Verdict) -> tuple[float, float, float]:
    """Saving per year with a 95% interval."""
    low, high = np.quantile(base.cost_draws - other.cost_draws, [0.025, 0.975])
    return base.cost - other.cost, float(low), float(high)


def serve_key_customers_first(
    key: np.ndarray, other: np.ndarray, target: np.ndarray, reserve: np.ndarray, lead_time: int, warm_up: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Keep the last `reserve` units for key customers. Returns stock and the units each group loses.

    All arrays are products x weeks. Orders of both groups arrive evenly over the week. Others are
    served until only the reserve is left. A reserve of zero means first come, first served.
    """
    on_hand = target[:, 0].copy()
    on_the_way = [np.zeros_like(on_hand) for _ in range(lead_time)]
    stock, lost_key, lost_other = (np.zeros_like(on_hand) for _ in range(3))
    for week in range(key.shape[1]):
        on_hand = on_hand + on_the_way.pop(0)
        on_the_way.append(np.maximum(target[:, week] - on_hand - sum(on_the_way), 0))
        k, o = key[:, week], other[:, week]
        open_stock = np.maximum(on_hand - reserve[:, week], 0)
        # While stock is above the reserve both groups draw on it in proportion to their orders.
        rate = np.minimum(1.0, np.divide(open_stock, k + o, out=np.ones_like(k), where=k + o > 0))
        served_other = o * rate
        served_key = np.minimum(k, on_hand - served_other)
        if week >= warm_up:
            stock += on_hand - (served_key + served_other) / 2
            lost_key += k - served_key
            lost_other += o - served_other
        on_hand = on_hand - served_key - served_other
    return stock / (key.shape[1] - warm_up), lost_key, lost_other
