"""Small statistics helpers for conversion-rate comparisons."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


def wilson_ci(successes, n, alpha: float = 0.05):
    """Wilson score interval for a binomial proportion. Works on scalars or arrays.

    Better behaved than the normal approximation when rates are small (e.g. ~1-3% conversion)
    or samples are small (e.g. minor countries/channels).
    """
    successes = np.asarray(successes, dtype=float)
    n = np.asarray(n, dtype=float)
    z = stats.norm.ppf(1 - alpha / 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = successes / n
        denom = 1 + z**2 / n
        center = (p + z**2 / (2 * n)) / denom
        half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
        lo, hi = center - half, center + half
    return np.where(n > 0, lo, np.nan), np.where(n > 0, hi, np.nan)


@dataclass
class ProportionTest:
    rate_a: float
    rate_b: float
    diff: float          # rate_a - rate_b
    diff_ci: tuple       # 95% CI of the difference (unpooled SE)
    relative_lift: float  # rate_a / rate_b - 1
    z: float
    p_value: float
    labels: tuple = ("A", "B")

    @property
    def significant(self) -> bool:
        return self.p_value < 0.05


def two_proportion_ztest(x_a, n_a, x_b, n_b, alpha: float = 0.05) -> ProportionTest:
    """Two-sided z-test for a difference in two proportions (pooled SE for the test,
    unpooled SE for the confidence interval)."""
    p_a, p_b = x_a / n_a, x_b / n_b
    pooled = (x_a + x_b) / (n_a + n_b)
    se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    z = (p_a - p_b) / se_pooled if se_pooled > 0 else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))
    se = np.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    crit = stats.norm.ppf(1 - alpha / 2)
    diff = p_a - p_b
    lift = p_a / p_b - 1 if p_b > 0 else np.nan
    return ProportionTest(p_a, p_b, diff, (diff - crit * se, diff + crit * se), lift, float(z), float(p_value))
