"""End-to-end test of the research pipeline on SYNTHETIC data (no network)."""
import json

import numpy as np
import pandas as pd

from ml import run_all
from ml.features import build_features
from ml.nyc311 import load
from ml.synthetic import make


def test_features_use_only_the_past(tmp_path):
    path = tmp_path / "s.csv"
    make(800, seed=1).to_csv(path, index=False)
    feat = build_features(load(str(path)))
    first = feat.iloc[0]
    # the first complaint has no earlier complaints: neighbour features at their "none" values
    assert first.open_500 == 0 and first.nn_dist_m == 500 and first.backlog_agency == 0
    assert (feat.backlog_agency >= 0).all() and feat.is_duplicate.isin([0, 1]).all()


def test_pipeline_writes_results(tmp_path):
    path = tmp_path / "s.csv"
    make(2500, seed=2).to_csv(path, index=False)
    out = tmp_path / "results"
    run_all.main(["--data", str(path), "--out", str(out)])
    for f in ["sla_metrics.csv", "duplicate_metrics.csv", "escalation_replay_gradient.csv", "REPORT.md",
              "fig_sla_curves.png", "fig_escalation_tradeoff.png", "fig_duplicates_pr.png", "summary.json"]:
        assert (out / f).exists(), f
    m = pd.read_csv(out / "sla_metrics.csv").set_index("model")
    assert np.isclose(m.loc["Majority class", "roc_auc"], 0.5)
    assert 0 <= m.loc["Gradient boosting", "roc_auc"] <= 1
    assert json.load(open(out / "summary.json"))["data"]["rows"] > 0
