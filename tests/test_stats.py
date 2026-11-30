import numpy as np
import pytest

from src.stats import two_proportion_ztest, wilson_ci


def test_wilson_contains_point_estimate():
    lo, hi = wilson_ci(30, 1000)
    assert lo < 0.03 < hi
    assert 0 <= lo and hi <= 1


def test_wilson_known_value():
    # 10/100 -> Wilson 95% CI ~ (0.0552, 0.1744)
    lo, hi = wilson_ci(10, 100)
    assert lo == pytest.approx(0.0552, abs=1e-3)
    assert hi == pytest.approx(0.1744, abs=1e-3)


def test_wilson_handles_zero_n():
    lo, hi = wilson_ci(np.array([0, 5]), np.array([0, 50]))
    assert np.isnan(lo[0]) and np.isnan(hi[0])
    assert lo[1] > 0


def test_ztest_detects_real_difference():
    t = two_proportion_ztest(300, 10_000, 200, 10_000)
    assert t.significant
    assert t.diff == pytest.approx(0.01)
    assert t.diff_ci[0] < 0.01 < t.diff_ci[1]
    assert t.relative_lift == pytest.approx(0.5)


def test_ztest_no_difference():
    t = two_proportion_ztest(100, 10_000, 100, 10_000)
    assert not t.significant
    assert t.p_value == pytest.approx(1.0)
