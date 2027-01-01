"""Exact TreeSHAP for the proposed (all-numeric) gradient-boosting model."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.common import SEED


def shap_importance(model, X: pd.DataFrame, n: int = 3000):
    """Mean |SHAP| per feature in log-odds, and the largest additivity error over the sample."""
    import shap
    sub = X.sample(min(n, len(X)), random_state=SEED)
    Z = np.asarray(model.named_steps["prep"].transform(sub), dtype=float)
    names = list(model.named_steps["prep"].get_feature_names_out())
    clf = model.named_steps["clf"]
    ex = shap.TreeExplainer(clf)
    sv = np.asarray(ex.shap_values(Z))
    err = float(np.abs(sv.sum(1) + np.ravel(ex.expected_value)[0] - clf.decision_function(Z)).max())
    imp = pd.DataFrame({"feature": names, "mean_abs_shap": np.abs(sv).mean(0)}).sort_values("mean_abs_shap", ascending=False)
    return imp.reset_index(drop=True), err, (sv, Z, names)
