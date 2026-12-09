"""Shared helpers: time-based split, model pipelines, metrics with bootstrap CIs."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, OrdinalEncoder, StandardScaler

SEED = 42


def time_split(df: pd.DataFrame, val_frac: float = 0.15, test_frac: float = 0.25):
    """Split by creation time: earliest rows train, then validation, then test."""
    t = df.created_date
    q_val, q_test = t.quantile(1 - val_frac - test_frac), t.quantile(1 - test_frac)
    tr = df[t < q_val]
    va = df[(t >= q_val) & (t < q_test)]
    te = df[t >= q_test]
    return tr, va, te


def cap_categories(train: pd.DataFrame, frames: list[pd.DataFrame], cols: list[str], top: int = 60) -> None:
    """Keep the ``top`` most frequent training categories per column; others -> OTHER (in place)."""
    for c in cols:
        keep = set(train[c].value_counts().index[:top])
        for f in frames:
            f[c] = f[c].where(f[c].isin(keep), "OTHER")


def _signed_log(x):
    x = np.asarray(x, dtype=float)
    return np.sign(x) * np.log1p(np.abs(x))


def make_models(cat_cols: list[str], num_cols: list[str]) -> dict:
    log1p = FunctionTransformer(_signed_log, feature_names_out="one-to-one")
    lr = Pipeline([
        ("prep", ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), cat_cols),
            ("num", Pipeline([("log", log1p), ("sc", StandardScaler())]), num_cols),
        ])),
        ("clf", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
    ])
    n_cat = len(cat_cols)
    gb = Pipeline([
        ("prep", ColumnTransformer([
            ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan,
                                   encoded_missing_value=np.nan), cat_cols),
            ("num", "passthrough", num_cols),
        ])),
        ("clf", HistGradientBoostingClassifier(
            categorical_features=list(range(n_cat)), learning_rate=0.06, max_iter=500,
            max_leaf_nodes=48, min_samples_leaf=40, l2_regularization=1.0,
            early_stopping=True, validation_fraction=0.1, n_iter_no_change=30, random_state=SEED)),
    ])
    return {
        "Majority class": DummyClassifier(strategy="prior"),
        "Logistic regression": lr,
        "Gradient boosting": gb,
    }


def best_f1_threshold(y, p) -> float:
    grid = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(y, p >= g, zero_division=0) for g in grid]
    return float(grid[int(np.argmax(scores))])


def scores(y, p, thr: float) -> dict:
    y = np.asarray(y); p = np.asarray(p)
    pred = p >= thr
    one_class = len(np.unique(y)) < 2
    return {
        "roc_auc": np.nan if one_class else roc_auc_score(y, p),
        "pr_auc": np.nan if one_class else average_precision_score(y, p),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "brier": brier_score_loss(y, p),
        "threshold": thr,
        "base_rate": float(y.mean()),
        "n": int(len(y)),
    }


def bootstrap_ci(y, p, metric, n_boot: int = 1000, seed: int = SEED):
    """95% percentile bootstrap CI of a metric over test rows."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y); p = np.asarray(p)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        if len(np.unique(y[idx])) < 2:
            continue
        vals.append(metric(y[idx], p[idx]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi)
