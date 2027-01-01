"""Leakage and correctness checks for the research pipeline, on SYNTHETIC data."""
import json

import numpy as np
import pandas as pd
import pytest

from ml import breach, equity, inflation, paths, recurrence, run_research, silent, workload
from ml.calibration import ece
from ml.features import _ts, add_recent_count, build_features
from ml.nyc311 import load
from ml.synthetic import make


@pytest.fixture(scope="module")
def feat(tmp_path_factory):
    path = tmp_path_factory.mktemp("d") / "s.csv"
    make(3000, seed=3).to_csv(path, index=False)
    return equity.add_groups(build_features(load(str(path))))


def test_training_labels_were_observable_at_the_cutoff(feat):
    tr, va, te, cuts = breach.matured_split(feat)
    due = lambda d: d.created_date + pd.to_timedelta(d.sla_hours, unit="h")
    assert due(tr).max() <= pd.Timestamp(cuts["train_cutoff"]) <= va.created_date.min()
    assert due(va).max() <= pd.Timestamp(cuts["test_start"]) <= te.created_date.min()


def test_training_data_does_not_change_when_the_future_does(feat):
    tr, _, _, cuts = breach.matured_split(feat)
    changed = feat.copy()
    later = changed.closed_date > pd.Timestamp(cuts["train_cutoff"])
    changed.loc[later, "closed_date"] += pd.Timedelta(days=90)
    changed.loc[later, "resolution_hours"] += 90 * 24
    tr2, _, _, _ = breach.matured_split(changed)
    pd.testing.assert_series_equal(tr.breach, tr2.breach)
    pd.testing.assert_series_equal(tr.sla_hours, tr2.sla_hours)


@pytest.mark.parametrize("unit", ["s", "ms", "us", "ns"])
def test_time_windows_do_not_depend_on_the_datetime_unit(unit):
    """Regression: with microsecond timestamps every window used to be 1000 times too long."""
    t = pd.Series([pd.Timestamp("2025-01-01"), pd.Timestamp("2025-01-01 12:00"), pd.Timestamp("2025-01-10")]).astype(f"datetime64[{unit}]")
    assert np.diff(_ts(t)) == pytest.approx([12.0, 204.0])
    d = add_recent_count(pd.DataFrame({"created_date": t, "k": 1}), ["k"], 1, "n")
    assert list(d.n) == [0, 1, 0]


def test_recurrence_looks_forward_for_labels_and_back_for_features():
    t = pd.Timestamp("2025-03-01")
    base = dict(complaint_type="SEWER", latitude=40.7, longitude=-73.9, is_duplicate=0)
    d = pd.DataFrame([{**base, "created_date": t, "closed_date": t + pd.Timedelta(days=1)},
                      {**base, "created_date": t + pd.Timedelta(days=5), "closed_date": t + pd.Timedelta(days=6)},
                      {**base, "created_date": t + pd.Timedelta(days=80), "closed_date": t + pd.Timedelta(days=81)}])
    out = recurrence.build(d)
    assert list(out.recurred) == [1, 0, 0] and list(out.prior_same_180d) == [0, 1, 2]


def test_equal_recall_thresholds_close_the_gap_within_budget():
    rng = np.random.default_rng(0)
    g = rng.choice(equity.TERTILES, 30_000); y = rng.random(30_000) < 0.3
    p = np.clip(0.3 * y + rng.random(30_000) * 0.5 - 0.15 * (g == "higher poverty"), 0, 1)
    one = equity.apply(p, g, equity.global_threshold(p, 0.2))
    eq = equity.apply(p, g, equity.equal_recall_thresholds(y, p, g, 0.2))
    assert equity.recall_gap(y, one, g) > 0.1 > 0.02 > equity.recall_gap(y, eq, g)
    assert eq.mean() == pytest.approx(0.2, abs=0.01)


def test_board_codes_and_ece():
    assert list(equity.board_code(pd.Series(["01 BROOKLYN", "14 QUEENS"]))) == [301, 414]
    assert equity.board_code(pd.Series(["UNSPECIFIED BROOKLYN"])).isna().all()
    assert ece([0, 1] * 50, [0.5] * 100) == pytest.approx(0)
    assert ece([1] * 100, [0.2] * 100) == pytest.approx(0.8)


def test_silent_tail_and_simulations():
    assert silent.tail(2, 20, 0.0) < 0.001 < silent.tail(20, 20, 0.0)
    r = inflation.run(np.random.default_rng(0).random(2000)).set_index(["rule", "attack", "copies"]).mean_percentile_gain
    now = r["Distinct reporters, saturating (CivicAI now)"]
    assert now["one person, repeat copies"].abs().max() == 0
    assert now["different accounts", 10] > 0  # fake accounts still work: a stated limitation
    assert set(workload.run(range(2)).columns) >= {"late_pct", "workload_cv"}


def test_files_stay_inside_the_project(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ROOT", str((tmp_path / "project").resolve())); monkeypatch.chdir(tmp_path)
    assert paths.project_path("project/results/a.csv") == (tmp_path / "project/results/a.csv").resolve()
    for outside in ("project/../other", "project-2/a", str(tmp_path)):
        with pytest.raises(SystemExit):
            paths.project_path(outside)


def test_full_run_is_labelled_synthetic(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ROOT", str(tmp_path.resolve()))
    out = tmp_path / "r"
    run_research.main(["--synthetic", "--out", str(out), "--boot", "30"])
    report = (out / "REPORT.md").read_text()
    assert "SYNTHETIC INPUT" in report
    s = json.load(open(out / "summary.json"))
    assert s["synthetic_input"] is True and s["shap_max_additivity_error"] < 1e-3
