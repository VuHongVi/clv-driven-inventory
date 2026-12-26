"""How often does a customer order, is the customer still active, and what is an order worth?

BG/NBD (Fader, Hardie and Lee, 2005) for the number of orders and Gamma-Gamma (Fader and Hardie, 2013)
for their value. The usual Python package, lifetimes, is archived and does not run on current numpy, so
the likelihoods are written out here. tests/test_purchase_model.py checks them against the estimates
that the authors published for the CDNOW sample.

Notation: x repeat orders, recency = time from the first to the last order, age = time since the first.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import betaln, gammaln, hyp2f1


@dataclass(frozen=True)
class PurchaseModel:
    r: float
    alpha: float
    a: float
    b: float
    log_likelihood: float

    def _odds_of_silence(self, x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> np.ndarray:
        ratio = ((self.alpha + age) / (self.alpha + recency)) ** (self.r + x)
        return np.where(x > 0, self.a / np.maximum(self.b + x - 1, 1e-9) * ratio, 0.0)

    def probability_active(self, x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> np.ndarray:
        """Chance that the customer has not left for good. Always 1 after a single order."""
        return 1 / (1 + self._odds_of_silence(x, recency, age))

    def expected_orders(
        self, x: np.ndarray, recency: np.ndarray, age: np.ndarray, horizon: float
    ) -> np.ndarray:
        """Expected number of orders during the next `horizon` weeks."""
        r, alpha, a, b = self.r, self.alpha, self.a, self.b
        z = horizon / (alpha + age + horizon)
        series = hyp2f1(r + x, b + x, a + b + x - 1, z)
        growth = 1 - ((alpha + age) / (alpha + age + horizon)) ** (r + x) * series
        return (a + b + x - 1) / (a - 1) * growth / (1 + self._odds_of_silence(x, recency, age))


def log_likelihood(parameters: np.ndarray, x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> np.ndarray:
    r, alpha, a, b = parameters
    alive = -(r + x) * np.log(alpha + age)
    left = np.log(a) - np.log(np.maximum(b + x - 1, 1e-9)) - (r + x) * np.log(alpha + recency)
    common = gammaln(r + x) - gammaln(r) + r * np.log(alpha) + betaln(a, b + x) - betaln(a, b)
    return common + np.where(x > 0, np.logaddexp(alive, left), alive)


def fit_purchase_model(x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> PurchaseModel:
    """Maximum likelihood from two starting points, on the log scale so that parameters stay positive."""

    def loss(log_parameters: np.ndarray) -> float:
        return -log_likelihood(np.exp(log_parameters), x, recency, age).mean()

    starts = np.log([[0.7, 6.0, 0.5, 2.0], [1.0, 10.0, 0.2, 1.5]])
    bounds = [(-6.0, 8.0)] * 4
    best = min((minimize(loss, s, method="L-BFGS-B", bounds=bounds) for s in starts), key=lambda f: f.fun)
    return PurchaseModel(*np.exp(best.x), log_likelihood=-best.fun * len(x))


def fit_order_value(x: np.ndarray, average_value: np.ndarray) -> np.ndarray:
    """Expected value of an order: the customer's own average, pulled towards the average of all.

    The fewer orders a customer has placed, the stronger the pull. Customers with one order get the
    average of all.
    """
    repeat = (x > 0) & (average_value > 0)
    n, value = x[repeat], average_value[repeat]

    def loss(log_parameters: np.ndarray) -> float:
        p, q, scale = np.exp(log_parameters)
        terms = gammaln(p * n + q) - gammaln(p * n) - gammaln(q) + q * np.log(scale)
        terms = terms + (p * n - 1) * np.log(value) + p * n * np.log(n)
        return -(terms - (p * n + q) * np.log(scale + n * value)).mean()

    start = np.log([2.0, 4.0, 500.0])
    p, q, scale = np.exp(minimize(loss, start, method="Nelder-Mead", options={"maxiter": 4000}).x)
    own = p * (scale + x * average_value) / np.maximum(p * x + q - 1, 1e-9)
    return np.where(repeat, own, p * scale / (q - 1))
