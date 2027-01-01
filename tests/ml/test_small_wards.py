"""Small-ward alert: no look-ahead, honest counting, and agreement with the app's current rule."""
import numpy as np
import pytest

from ml import bengaluru, small_wards as sw

NAMES = [sw.CURRENT, "pool 3, L=8", "scan, L=26", "cusum 50, L=8", "pool 2, L=8, ranked"]


@pytest.fixture(scope="module")
def X():
    rng = np.random.default_rng(0)
    return rng.poisson(np.array([2, 4, 8, 15, 30, 60]) * np.linspace(1, 1.5, 110)[:, None])


@pytest.mark.parametrize("name", NAMES)
def test_an_alert_never_uses_later_weeks(X, name):
    later = X.copy(); later[80:] = later[80:] * 3 + 7
    a, b = sw.Method(sw.City(X), name).clean[:80], sw.Method(sw.City(later), name).clean[:80]
    np.testing.assert_allclose(a, b)


def test_simulated_drop_matches_a_full_recalculation(X):
    """detect() reuses the city's expected counts; changing one ward for real must give the same values."""
    city = sw.City(X); span = np.arange(70, 74); Y = X.astype(float); Y[span, 3] //= 2
    changed = sw.City(Y); changed.rest = city.rest.copy(); changed.rest[span] = Y[span].sum(1, keepdims=True) - Y[span]
    mu_before, mu_after = city.expected(3, 8)[0], changed.expected(3, 8)[0]
    np.testing.assert_allclose(mu_before[span, 3], mu_after[span, 3])   # the drop does not lower its own baseline


def test_current_rule_is_the_app_rule(X):
    m = sw.Method(sw.City(X), sw.CURRENT); flag, _ = bengaluru.app_flags(X.astype(float), X[8:].astype(float))
    np.testing.assert_array_equal(m.clean[8:] < bengaluru.ALARM_P, flag)


def test_alerts_are_muted_for_four_weeks():
    assert sw.alerts(np.ones((11, 1), bool))[:, 0].nonzero()[0].tolist() == [0, 5, 10]


def test_cutoff_respects_the_budget_and_large_drops_are_found(X):
    m = sw.Method(sw.City(X), "pool 3, L=8"); rows = np.arange(40, 110); cut = m.cutoff(rows, 0.2)
    assert m.alerts_per_week(rows, cut) <= 0.2
    found = m.detect(rows, cut, 0.7, 2)
    assert (np.diff(found, axis=0) >= 0).all() and found[-1][:, 5].mean() > 0.9 > found[-1][:, 0].mean()
    assert m.detect(rows, cut, 0.0, 1)[-1].mean() < 0.2   # chance: about 4 weeks x 0.2 alerts / 6 wards
