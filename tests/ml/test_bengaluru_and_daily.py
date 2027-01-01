"""Bengaluru silent-ward replication and the daily review list."""
import numpy as np
import pandas as pd
import pytest

from ml import bengaluru, daily, silent


@pytest.fixture(scope="module")
def raw():
    rng = np.random.default_rng(1); rows = []
    for ward, rate in (("A", 3), ("B", 1), ("C", 5)):
        for day in pd.date_range("2021-01-01", "2022-12-31"):
            rows += [(day, ward, "Whatsapp" if rng.random() < 0.5 else "Newspaper")] * rng.poisson(rate)
    rows += [(pd.Timestamp("2022-05-02"), "New ward", "Whatsapp")] * 50 + [(pd.Timestamp("1900-01-01"), "A", "Whatsapp")] * 9
    return pd.DataFrame(rows, columns=["created", "ward", "mode"])


def test_weeks_are_complete_and_wards_fixed(raw):
    w = bengaluru.weekly(raw, 2022)
    assert list(w.columns) == ["A", "B", "C"]          # a ward created later is left out
    assert (w.index.dayofweek == 0).all() and w.index.min() >= pd.Timestamp("2022-01-01")
    assert w.index.max() + pd.Timedelta(days=6) <= pd.Timestamp("2022-12-31")
    first = raw[(raw.ward == "A") & (raw.created >= w.index[0]) & (raw.created < w.index[1])]
    assert w.iloc[0]["A"] == len(first)
    assert bengaluru.weekly(raw, 2022, "resident").to_numpy().sum() < w.to_numpy().sum()


def test_detail_agrees_with_the_published_table(raw):
    w = bengaluru.weekly(raw, 2022)
    plain = silent.evaluate(w); table, detail = silent.evaluate(w, with_detail=True)
    pd.testing.assert_frame_equal(plain, table)
    for r in table.itertuples():
        assert detail["false_alarm"][r.method].mean() == pytest.approx(r.false_alarm_rate_test)
        assert detail["detected"][r.method, 0.5].mean() == pytest.approx(r.detected_at_50pct_drop)


def test_staff_names_are_never_read():
    assert not any("Staff" in c for c in bengaluru.COLUMNS)


def test_expected_hits_averages_ties():
    assert daily.expected_hits([3, 2, 1], [1, 0, 1], 1) == 1
    assert daily.expected_hits([1, 1, 1, 1], [1, 0, 0, 1], 2) == 1       # all tied: base rate
    assert daily.expected_hits([2, 1, 1], [1, 1, 0], 2) == 1.5
    assert daily.expected_hits([2, 1], [1, 1], 5) == 2


def test_daily_lookup_row_has_no_difference_from_itself():
    te = pd.DataFrame({"created_date": pd.date_range("2025-01-01", periods=400, freq="3h"), "breach": np.tile([1, 0, 0, 1], 100)})
    t = daily.evaluate(te, {daily.LOOKUP: te.breach.to_numpy() * 1.0}, budgets=(2,), n_boot=50).set_index("ranking")
    assert t.loc[daily.LOOKUP, "precision"] == 1 and t.loc[daily.LOOKUP, "ci_high"] == 0
    assert t.loc["Random order", "precision"] == pytest.approx(0.5)
