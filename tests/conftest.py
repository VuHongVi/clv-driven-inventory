from __future__ import annotations

import numpy as np
import pytest

from clv_inventory.data import Demand


def make_demand(regular: np.ndarray, bulk: np.ndarray | None = None, price: float = 2.0) -> Demand:
    n = len(regular)
    return Demand(
        products=np.array([f"P{i:03d}" for i in range(n)]),
        regular=regular.astype(float),
        bulk=np.zeros_like(regular, dtype=float) if bulk is None else bulk.astype(float),
        price=np.full(n, price),
        first_week=np.zeros(n, dtype=int),
    )


@pytest.fixture(scope="session")
def shop() -> Demand:
    """80 products with random demand, a strong season and a few bulk orders over 105 weeks."""
    rng = np.random.default_rng(5)
    season = np.tile(np.r_[np.full(35, 0.7), np.full(17, 1.8)], 3)[:105]
    level = rng.gamma(2, 10, 80)[:, None]
    regular = rng.poisson(level * season)
    bulk = np.where(rng.random((80, 105)) < 0.01, 10 * level, 0).round()
    return make_demand(regular, bulk)
