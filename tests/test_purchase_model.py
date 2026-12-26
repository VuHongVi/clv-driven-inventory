"""Is the customer model implemented correctly?"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import approx_fprime

from clv_inventory.purchase_model import (
    fit_order_value,
    fit_purchase_model,
    minimise,
    order_count_loss,
    order_value_loss,
)

CDNOW = Path(__file__).resolve().parents[1] / "data" / "raw" / "cdnow_customers_summary.csv"


@pytest.fixture(scope="module")
def cdnow() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not CDNOW.exists():
        pytest.skip("run: python ingestion/download.py cdnow_customers_summary.csv")
    with CDNOW.open(encoding="utf-8") as handle:
        rows = [(float(r["frequency"]), float(r["recency"]), float(r["T"])) for r in csv.DictReader(handle)]
    return tuple(np.array(rows).T)


def test_matches_the_estimates_the_authors_published(cdnow):
    """Fader, Hardie and Lee (2005), table 2: r .243, alpha 4.414, a .793, b 2.426, LL -9582.4."""
    model = fit_purchase_model(*cdnow)
    assert model.r == pytest.approx(0.243, abs=0.001)
    assert model.alpha == pytest.approx(4.414, abs=0.01)
    assert model.a == pytest.approx(0.793, abs=0.005)
    assert model.b == pytest.approx(2.426, abs=0.02)
    assert model.log_likelihood == pytest.approx(-9582.4, abs=0.1)


def test_expected_orders_match_the_published_example(cdnow):
    """The authors' note works out one customer: x 2, recency 30.43, age 38.86 gives 1.226 in 39 weeks."""
    model = fit_purchase_model(*cdnow)
    expected = model.expected_orders(np.array([2.0]), np.array([30.43]), np.array([38.86]), 39.0)
    assert expected[0] == pytest.approx(1.226, abs=0.005)


def test_silence_lowers_the_chance_of_being_active(cdnow):
    model = fit_purchase_model(*cdnow)
    age = np.array([10.0, 15.0, 20.0, 30.0, 50.0])
    chance = model.probability_active(np.full(5, 6.0), np.full(5, 10.0), age)
    assert np.all(np.diff(chance) < 0)
    assert np.all((chance > 0) & (chance <= 1))


def test_silence_says_more_about_frequent_customers(cdnow):
    model = fit_purchase_model(*cdnow)
    chance = model.probability_active(np.array([2.0, 20.0]), np.array([30.0, 30.0]), np.array([40.0, 40.0]))
    assert chance[1] < chance[0]


def test_one_order_says_nothing_about_leaving(cdnow):
    model = fit_purchase_model(*cdnow)
    assert model.probability_active(np.zeros(1), np.zeros(1), np.array([52.0]))[0] == 1


def simulate(n: int, r: float, alpha: float, a: float, b: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Customers who behave exactly as the model says."""
    rng = np.random.default_rng(3)
    rate, leave = rng.gamma(r, 1 / alpha, n), rng.beta(a, b, n)
    age, x, recency = rng.uniform(40, 80, n), np.zeros(n), np.zeros(n)
    clock, here = np.zeros(n), np.ones(n, dtype=bool)
    while here.any():
        clock = clock + rng.exponential(1 / rate)
        here &= clock < age
        x, recency = x + here, np.where(here, clock, recency)
        here &= rng.random(n) > leave
    return x, recency, age


def test_recovers_known_parameters():
    model = fit_purchase_model(*simulate(30_000, r=0.8, alpha=8.0, a=0.7, b=2.5))
    assert (model.r, model.alpha) == pytest.approx((0.8, 8.0), rel=0.07)
    assert model.a / (model.a + model.b) == pytest.approx(0.7 / 3.2, rel=0.07)


def test_order_value_is_pulled_towards_the_average():
    rng = np.random.default_rng(1)
    x = np.repeat([1.0, 20.0], 2000)
    spend_level = rng.gamma(4, 50, 4000)
    average = np.array([rng.gamma(2 * k, level / (2 * k)) for k, level in zip(x, spend_level, strict=True)])
    value = fit_order_value(x, average)
    pull = np.abs(value - average) / np.abs(average - average.mean())
    assert np.median(pull[x == 1]) > 3 * np.median(pull[x == 20])
    assert fit_order_value(np.r_[x, 0.0], np.r_[average, 0.0])[-1] == pytest.approx(average.mean(), rel=0.1)


@pytest.mark.parametrize(
    ("loss", "point"),
    [
        (order_count_loss(*simulate(3_000, 0.8, 8.0, 0.7, 2.5)), [0.8, 7.0, 0.4, 2.0]),
        (
            order_value_loss(np.arange(1.0, 201), np.random.default_rng(6).gamma(4, 90, 200)),
            [2.0, 4.0, 500.0],
        ),
    ],
)
def test_the_exact_slope_agrees_with_small_steps(loss, point):
    exact = loss(np.log(point))[1]
    stepped = approx_fprime(np.log(point), lambda p: loss(p)[0], 1e-6)
    assert exact == pytest.approx(stepped, abs=1e-5)


def test_the_answer_does_not_depend_on_where_the_search_starts():
    """The slope is zero at the answer, so every start gives the same digits."""
    loss = order_count_loss(*simulate(3_000, 0.8, 8.0, 0.7, 2.5))
    first, _ = minimise(loss, [[0.7, 6.0, 0.5, 2.0]])
    second, _ = minimise(loss, [[1.5, 15.0, 0.2, 1.0]])
    assert first == pytest.approx(second, rel=1e-8)
