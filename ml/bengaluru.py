"""Silent-ward detection repeated on Bengaluru complaints (an Indian setting).

    python -m ml.bengaluru --download --data data/bengaluru.csv.gz
    python -m ml.bengaluru --data data/bengaluru.csv.gz --year 2025 --out results/bengaluru      # one year
    python -m ml.bengaluru --data data/bengaluru.csv.gz --year 2025 --channels resident --out results/bengaluru
    python -m ml.bengaluru --report --out results/bengaluru                                       # combine all runs

Data: BBMP Sahaaya 2.0 grievances compiled by V. Mathew, github.com/Vonter/bbmp-citizen-grievances,
Open Database License 1.0, pinned to one commit and checked by hash. It has no closing date, so breach and
recurrence experiments cannot be run on it. Staff names and remarks are in the file and are never read here.

Protocol, fixed before any result was seen: ml.silent.evaluate is used as it was for New York; the 198 wards
in use in 2021; each full calendar year 2021-2025 on its own, all reported; 2025 is the headline because it is
the New York year. Wards were redrawn in 2026, so that year is left out.
As in New York, drops are artificial: real weekly counts are thinned. There is no ground truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

from ml.common import SEED
from ml.paths import project_path
from ml.run_all import md_table
from ml.silent import WINDOW, evaluate

COMMIT = "d5f684c452af479ffdf577f6574873857041e0cc"
SHA256 = "cd7c20690a52e7a64243c61dbe8125cbb384aa886be59ebe2d7c9c21a148c37d"
URL = f"https://raw.githubusercontent.com/Vonter/bbmp-citizen-grievances/{COMMIT}/data/citizen-grievances.csv.gz"
COLUMNS = ["Grievance Date", "Ward Name", "Grievance Mode"]
RESIDENT = ["Sahaaya Helpline", "Nammabengaluru App", "Whatsapp"]
DROPS = (0.3, 0.5, 0.7)
MIN_EXPECTED, ALARM_P = 5.0, 0.01   # same values as backend/app/services/equity_service.py
PROPOSED, UNADJUSTED = "Proposed: NB tail, citywide-adjusted", "NB tail, own history only"


def digest(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def download(path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(URL, path)
    if digest(path) != SHA256:
        raise SystemExit(f"{path} does not match the expected hash; do not use it")


def load(path) -> pd.DataFrame:
    d = pd.read_csv(path, usecols=COLUMNS).rename(columns={"Grievance Date": "created", "Ward Name": "ward", "Grievance Mode": "mode"})
    d["created"] = pd.to_datetime(d.created)   # placeholder dates (1900, 2048) fall outside every year used
    return d


def weekly(d: pd.DataFrame, year: int, channels: str = "all") -> pd.DataFrame:
    """Complete Monday-to-Sunday weeks by ward, for the wards in use in 2021."""
    wards = sorted(d.ward[d.created.dt.year == 2021].unique())
    d = d[(d.created.dt.year == year) & d.ward.isin(wards)]
    if channels == "resident":
        d = d[d["mode"].isin(RESIDENT)]
    w = d.groupby([pd.Grouper(key="created", freq="W-MON", label="left", closed="left"), "ward"]).size().unstack(fill_value=0)
    return w.reindex(columns=wards, fill_value=0).iloc[1:-1]


def expected_counts(X: np.ndarray) -> np.ndarray:
    """Citywide-adjusted expected count for every ward and week from week WINDOW on."""
    rest = X.sum(1, keepdims=True) - X
    mean = lambda a: np.stack([a[t - WINDOW:t].mean(0) for t in range(WINDOW, len(a))])
    return mean(X) * rest[WINDOW:] / np.maximum(mean(rest), 1e-9)


def app_flags(X: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The app's own alert for counts x in weeks WINDOW.. given history X: (flagged, enough data)."""
    base = np.stack([X[t - WINDOW:t].mean(0) for t in range(WINDOW, len(X))])
    sq = np.stack([((X[t - WINDOW:t] - X[t - WINDOW:t].mean(0)) ** 2).mean(0) for t in range(WINDOW, len(X))])
    alpha = np.maximum((sq - base) / np.maximum(base, 1) ** 2, 0)
    mu = expected_counts(X); ok = mu >= MIN_EXPECTED
    m, a = np.where(ok, mu, 1.0), np.where(alpha <= 1e-9, 1.0, alpha)
    p = np.where(alpha <= 1e-9, poisson.cdf(x, m), nbinom.cdf(x, 1 / a, 1 / (1 + a * m)))
    return ok & (p < ALARM_P), ok


def app_rule(X: np.ndarray, draws: int = 20) -> dict:
    rng = np.random.default_rng(SEED); now = X[WINDOW:]
    flag, ok = app_flags(X, now)
    row = {"share_of_ward_weeks_with_enough_data": ok.mean(), "false_alarm_rate": flag[ok].mean(), "false_alarms_per_week_citywide": flag.sum() / len(now)}
    for q in DROPS:
        row[f"detected_at_{int(q * 100)}pct_drop"] = np.mean([app_flags(X, rng.binomial(now.astype(int), 1 - q))[0][ok].mean() for _ in range(draws)])
    return row


def intervals(false: dict, n: int = 2000) -> dict:
    """95% bootstrap intervals that resample wards and weeks, because alarms cluster in both."""
    rng = np.random.default_rng(SEED); a, b = false[PROPOSED].astype(float), false[UNADJUSTED].astype(float)
    D, T = a.shape; out = []
    for _ in range(n):
        i = np.ix_(rng.integers(0, D, D), rng.integers(0, T, T))
        out.append((a[i].mean(), b[i].mean(), a[i].mean() - b[i].mean()))
    lo, hi = np.percentile(out, [2.5, 97.5], axis=0)
    return {k: (float(lo[j]), float(hi[j])) for j, k in enumerate(("adjusted", "unadjusted", "difference"))}


def by_volume(X: np.ndarray, detail: dict) -> pd.DataFrame:
    mu = expected_counts(X)[detail["test_weeks"] - WINDOW].T
    rows = []
    for lo, hi in ((0, 5), (5, 10), (10, 20), (20, np.inf)):
        m = (mu >= lo) & (mu < hi)
        if m.any():
            rows.append({"expected_reports_per_week": f"{lo}+" if hi == np.inf else f"{lo} to {hi}", "ward_weeks": int(m.sum()),
                         "false_alarm_rate": detail["false_alarm"][PROPOSED][m].mean(),
                         **{f"detected_at_{int(q * 100)}pct_drop": detail["detected"][PROPOSED, q][m].mean() for q in DROPS}})
    return pd.DataFrame(rows)


def run(w: pd.DataFrame) -> dict:
    X = w.to_numpy(float)
    table, detail = evaluate(w, DROPS, with_detail=True)
    return {"wards": X.shape[1], "weeks": X.shape[0], "complaints": int(X.sum()), "median_reports_per_ward_week": float(np.median(X)),
            "methods": table.to_dict("records"), "false_alarm_ci": intervals(detail["false_alarm"]),
            "by_volume": by_volume(X, detail).to_dict("records"), "app_rule": app_rule(X)}


def report(out: Path) -> None:
    runs = [json.loads(p.read_text()) for p in sorted(out.glob("run_*.json"))]
    runs.sort(key=lambda r: (r["channels"] != "all", r["year"]))
    main, ci, app, vol = [], [], [], []
    for r in runs:
        key = {"year": r["year"], "channels": r["channels"]}
        main += [{**key, **m} for m in r["methods"]]
        ci.append({**key, "wards": r["wards"], "complaints": r["complaints"], "median_reports_per_ward_week": r["median_reports_per_ward_week"],
                   **{f"{k}_95ci": tuple(v) for k, v in r["false_alarm_ci"].items()}})
        app.append({**key, **r["app_rule"]})
        vol += [{**key, **v} for v in r["by_volume"]]
    tables = {"silent_semi_synthetic": main, "false_alarm_intervals": ci, "app_rule": app, "by_volume": vol}
    tables = {k: pd.DataFrame(v) for k, v in tables.items()}
    for k, t in tables.items():
        t.to_csv(out / f"{k}.csv", index=False)
    (out / "REPORT.md").write_text(f"""# Silent-ward detection in Bengaluru

**SEMI-SYNTHETIC: real weekly complaint counts with artificial drops.** There is no record of real drops in reporting.

Data: BBMP Sahaaya 2.0 grievances compiled by V. Mathew ([source](https://github.com/Vonter/bbmp-citizen-grievances), commit `{COMMIT[:10]}`,
SHA-256 `{SHA256[:16]}…`), Open Database License 1.0. Only date, ward and channel were read. The data has no closing date.

Same method and code as New York (`ml/silent.py`), not retuned. 198 wards, each year on its own, first 60% of weeks for setting cutoffs
(target: 5% false alarms) and the rest for testing. `resident` keeps only the helpline, app and WhatsApp. Seed {SEED}.

## Methods compared

{md_table(tables["silent_semi_synthetic"])}

## False-alarm intervals

95% bootstrap over wards and weeks. `difference` is adjusted minus unadjusted; below zero favours the adjustment.

{md_table(tables["false_alarm_intervals"])}

## Proposed method by ward size

{md_table(tables["by_volume"])}

## The alert rule used in the app

Flags p < {ALARM_P} when at least {MIN_EXPECTED:.0f} reports were expected, with nothing learned beforehand. Rates cover ward-weeks with enough data.

{md_table(tables["app_rule"])}
""")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data/bengaluru.csv.gz"); ap.add_argument("--out", default="results/bengaluru")
    ap.add_argument("--year", type=int, choices=range(2021, 2026)); ap.add_argument("--channels", choices=["all", "resident"], default="all")
    ap.add_argument("--download", action="store_true"); ap.add_argument("--report", action="store_true")
    a = ap.parse_args(argv); a.data, out = project_path(a.data), project_path(a.out)
    if a.download:
        download(a.data)
    if a.year:
        if digest(a.data) != SHA256:
            raise SystemExit("input does not match the pinned version")
        out.mkdir(parents=True, exist_ok=True)
        r = {"year": a.year, "channels": a.channels, "seed": SEED, "sha256": SHA256, "commit": COMMIT, **run(weekly(load(a.data), a.year, a.channels))}
        project_path(out / f"run_{a.year}_{a.channels}.json").write_text(json.dumps(r, indent=2, default=float))
    if a.report:
        report(out)


if __name__ == "__main__":
    main()
