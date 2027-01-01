"""The corrected paper experiments use only labels that were known in time."""
import pandas as pd

from ml.duplicates import CAT_COLS
from ml.paper import SETTLE, duplicate_split


def _feat():
    t = pd.date_range("2025-01-01", periods=200, freq="D")
    d = pd.DataFrame({"created_date": t, "closed_date": t + pd.Timedelta(days=1), "is_duplicate": 1, **{c: "A" for c in CAT_COLS}})
    d["agency"] = "DEP"
    return d


def test_duplicate_labels_are_those_visible_at_the_cutoff():
    d = _feat(); cut = d.created_date.quantile(0.60)
    late = d.index[d.created_date < cut - SETTLE][-3:]
    d.loc[late, "closed_date"] = cut + pd.Timedelta(days=30)   # closed as a duplicate only after training ended
    tr, _, _ = duplicate_split(d)
    assert tr.loc[late, "is_duplicate"].eq(0).all() and tr.drop(late).is_duplicate.eq(1).all()


def test_complaints_too_new_to_have_settled_labels_are_left_out_but_all_test_rows_stay():
    d = _feat(); tr, va, te = duplicate_split(d)
    cut_val, cut_test = d.created_date.quantile(0.60), d.created_date.quantile(0.75)
    assert tr.created_date.max() <= cut_val - SETTLE and va.created_date.max() <= cut_test - SETTLE
    assert len(te) == (d.created_date >= cut_test).sum()
