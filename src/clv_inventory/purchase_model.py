"""How often does a customer order, is the customer still active, and what is an order worth?

BG/NBD (Fader, Hardie and Lee, 2005) for the number of orders and Gamma-Gamma (Fader and Hardie, 2013)
for their value. The usual Python package, lifetimes, is archived and does not run on current numpy, so
the likelihoods are written out here. tests/test_purchase_model.py checks them against the estimates
that the authors published for the CDNOW sample.

Notation: x repeat orders, recency = time from the first to the last order, age = time since the first.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize, root
from scipy.special import betaln, expit, gammaln, hyp2f1, psi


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


Loss = Callable[[np.ndarray], tuple[float, np.ndarray]]


def minimise(loss: Loss, starts: list[list[float]]) -> tuple[np.ndarray, float]:
    """Parameters with the lowest loss, searched on the log scale so that they stay positive.

    `loss` returns its value and its exact slope per log parameter. The search stops where that slope
    is zero, and not where the loss hardly changes: a loose stop leaves the fifth digit to the
    computer, and two computers then publish different numbers.
    """
    bounds = [(-6.0, 12.0)] * len(starts[0])
    fits = [minimize(loss, np.log(s), jac=True, method="L-BFGS-B", bounds=bounds) for s in starts]
    best = min(fits, key=lambda fit: fit.fun)
    polished = root(lambda p: loss(p)[1], best.x, tol=1e-13).x
    final = polished if loss(polished)[0] <= best.fun + 1e-12 else best.x
    return np.exp(final), float(loss(final)[0])


def order_count_loss(x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> Loss:
    """Minus the average BG/NBD log-likelihood per customer, and its slope."""

    def loss(log_parameters: np.ndarray) -> tuple[float, np.ndarray]:
        r, alpha, a, b = parameters = np.exp(log_parameters)
        repeat, before = x > 0, np.maximum(b + x - 1, 1e-9)
        alive = -(r + x) * np.log(alpha + age)
        left = np.log(a) - np.log(before) - (r + x) * np.log(alpha + recency)
        common = gammaln(r + x) - gammaln(r) + r * np.log(alpha) + betaln(a, b + x) - betaln(a, b)
        value = common + np.where(repeat, np.logaddexp(alive, left), alive)
        gone = np.where(repeat, expit(left - alive), 0.0)  # share of the likelihood in which they left
        slope = [
            psi(r + x) - psi(r) + np.log(alpha)
            - (1 - gone) * np.log(alpha + age) - gone * np.log(alpha + recency),
            r / alpha - (r + x) * ((1 - gone) / (alpha + age) + gone / (alpha + recency)),
            psi(a + b) - psi(a + b + x) + gone / a,
            psi(b + x) - psi(a + b + x) - psi(b) + psi(a + b) - gone / before,
        ]  # fmt: skip
        return -value.mean(), -np.array([part.mean() for part in slope]) * parameters

    return loss


def fit_purchase_model(x: np.ndarray, recency: np.ndarray, age: np.ndarray) -> PurchaseModel:
    """Maximum likelihood from two starting points."""
    starts = [[0.7, 6.0, 0.5, 2.0], [1.0, 10.0, 0.2, 1.5]]
    parameters, loss = minimise(order_count_loss(x, recency, age), starts)
    return PurchaseModel(*map(float, parameters), log_likelihood=-loss * len(x))


def order_value_loss(n: np.ndarray, value: np.ndarray) -> Loss:
    """Minus the average Gamma-Gamma log-likelihood per customer with n repeat orders, and its slope."""

    def loss(log_parameters: np.ndarray) -> tuple[float, np.ndarray]:
        p, q, scale = parameters = np.exp(log_parameters)
        total, log_total = scale + n * value, np.log(scale + n * value)
        terms = gammaln(p * n + q) - gammaln(p * n) - gammaln(q) + q * np.log(scale)
        terms = terms + (p * n - 1) * np.log(value) + p * n * np.log(n) - (p * n + q) * log_total
        slope = [
            n * (psi(p * n + q) - psi(p * n) + np.log(value) + np.log(n) - log_total),
            psi(p * n + q) - psi(q) + np.log(scale) - log_total,
            q / scale - (p * n + q) / total,
        ]
        return -terms.mean(), -np.array([part.mean() for part in slope]) * parameters

    return loss


def fit_order_value(x: np.ndarray, average_value: np.ndarray) -> np.ndarray:
    """Expected value of an order: the customer's own average, pulled towards the average of all.

    The fewer orders a customer has placed, the stronger the pull. Customers with one order get the
    average of all.
    """
    repeat = (x > 0) & (average_value > 0)
    (p, q, scale), _ = minimise(order_value_loss(x[repeat], average_value[repeat]), [[2.0, 4.0, 500.0]])
    own = p * (scale + x * average_value) / np.maximum(p * x + q - 1, 1e-9)
    return np.where(repeat, own, p * scale / (q - 1))
