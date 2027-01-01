"""A reporting-drop alert for small wards, developed and tested on Bengaluru complaints.

    python -m ml.small_wards --stage select --data data/bengaluru.csv.gz --out results/small_wards
    python -m ml.small_wards --stage test   --data data/bengaluru.csv.gz --out results/small_wards

PROTOCOL (written and committed before the test stage was run)
  Problem    The weekly alert (ml.silent, used in the app) misses most drops in wards with few reports.
  Drops      ARTIFICIAL: from week s a ward's real counts are thinned by 30, 50 or 70% for 4 weeks. One ward at a time;
             the rest of the city is unchanged. There is no record of real drops.
  Detected   An alert in weeks s..s+3, and none in week s-1 (an alert that was already on does not count).
  Workload   New alerts per week over all wards on untouched data; after an alert a ward is muted for 4 weeks.
             Every method gets the same budget: 2 a week. Some of these may be real drops, so this is an upper bound on false alarms.
  Chance     The same measure with no drop added. A detection rate means little unless it is well above this.
  Primary    Share of 50% drops detected within 4 weeks.
  Tuning     2021-2023 sets each method's cutoff to the budget. 2024 picks one design: highest primary measure among
             designs that stay within 3 alerts a week on 2024. The cutoff is then set again on 2021-2024.
  Test       2025, once, for the chosen design and two references: the current rule with its cutoff set to the same budget, and
             the current rule as it is in the app. 2025 had already been seen for the current rule, not for any new design.
  Secondary  30 and 70% drops, by ward size, by weeks since the start, resident channels only, and a comparison with cutoffs
             matched on 2025 itself (not usable in practice; it separates ranking quality from calibration drift).

DESIGNS  Expected count = ward's baseline mean x change of all other wards. The baseline is the L = 8 or 26 weeks that end 4 weeks ago,
         so a drop cannot lower its own baseline during the 4 weeks tested. Dispersion is estimated from the past and averaged
         with the citywide value, because one small ward gives a poor estimate.
  pool k     negative-binomial lower tail of the last k weeks together, k = 1..4
  scan       smallest of the four pool values
  cusum d    largest log-likelihood ratio for a drop of d (30 or 50%) over the last 1..4 weeks
  Each with a fixed cutoff, or with its value first ranked against all wards in the previous 52 weeks (`ranked`).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

from ml import bengaluru
from ml.common import SEED
from ml.paths import project_path
from ml.run_all import md_table

GUARD, HORIZON, MUTE, BUDGET, LIMIT = 4, 4, 4, 2.0, 3.0
DROPS = (0.3, 0.5, 0.7)
CURRENT = "current weekly rule"
DESIGNS = [f"{m}, L={L}{c}" for m in ("pool 1", "pool 2", "pool 3", "pool 4", "scan", "cusum 30", "cusum 50")
           for L in (8, 26) for c in ("", ", ranked")]


def series(path, last_year: int, channels: str = "all") -> pd.DataFrame:
    """Complete weeks from February 2020 to the end of last_year, for the 198 wards in use in 2021."""
    d = bengaluru.load(path)
    wards = sorted(d.ward[d.created.dt.year == 2021].unique())
    d = d[d.created.between("2020-02-01", f"{last_year}-12-31 23:59:59") & d.ward.isin(wards)]
    if channels == "resident":
        d = d[d["mode"].isin(bengaluru.RESIDENT)]
    w = d.groupby([pd.Grouper(key="created", freq="W-MON", label="left", closed="left"), "ward"]).size().unstack(fill_value=0)
    return w.reindex(columns=wards, fill_value=0).iloc[1:-1]


def rolling(a: np.ndarray, k: int, end_lag: int = 0) -> np.ndarray:
    """Sum of the k rows ending end_lag rows before each row; NaN where history is too short."""
    c = np.vstack([np.zeros((1, a.shape[1])), np.cumsum(a, 0)]); out = np.full(a.shape, np.nan)
    t = np.arange(k - 1 + end_lag, len(a)); out[t] = c[t - end_lag + 1] - c[t - end_lag - k + 1]
    return out


def tail(x, mu, alpha):
    m = np.maximum(np.nan_to_num(mu, nan=1.0), 0.1); a = np.where(alpha > 1e-9, alpha, 1.0)
    p = np.where(alpha > 1e-9, nbinom.cdf(x, 1 / a, 1 / (1 + a * m)), poisson.cdf(x, m))
    return np.where(np.isnan(mu), 1.0, p)


class City:
    """Everything that depends only on untouched data, so that one ward can be changed at a time."""

    def __init__(self, X: np.ndarray):
        self.X = X.astype(float); self.rest = self.X.sum(1, keepdims=True) - self.X; self._cache = {}

    def expected(self, k: int, L: int):
        """Mean and dispersion for the sum of the last k weeks. Uses own-ward data only from 4 or more weeks ago."""
        if (k, L) not in self._cache:
            mu = rolling(self.X, L, GUARD) / L * rolling(self.rest, k) / np.maximum(rolling(self.rest, L, GUARD) / L, 1e-9)
            over = np.nan_to_num((rolling(self.X, k) - mu) ** 2 - mu); sq = np.nan_to_num(mu ** 2)
            num, den = np.nan_to_num(rolling(over, 26, GUARD)), np.nan_to_num(rolling(sq, 26, GUARD))
            own = num / np.maximum(den, 1e-9); city = num.sum(1, keepdims=True) / np.maximum(den.sum(1, keepdims=True), 1e-9)
            self._cache[k, L] = mu, np.maximum((np.maximum(own, 0) + np.maximum(city, 0)) / 2, 0)
        return self._cache[k, L]

    def statistic(self, name: str, rows: np.ndarray, Y: np.ndarray) -> np.ndarray:
        """Small = suspicious. Y is the count matrix to judge (same shape as X); only `rows` are returned."""
        if name == CURRENT:
            out = []
            for t in rows:
                h = Y[t - 8:t]; base = h.mean(0); mu = base * self.rest[t] / np.maximum(self.rest[t - 8:t].mean(0), 1e-9)
                a = np.maximum((((h - base) ** 2).mean(0) - base) / np.maximum(base, 1) ** 2, 0)
                out.append(np.where(mu >= bengaluru.MIN_EXPECTED, tail(Y[t], mu, a), 1.0))
            return np.array(out)
        method, L = name.split(", L="); L = int(L)
        def pool(k):
            mu, a = self.expected(k, L); return tail(sum(Y[rows - j] for j in range(k)), mu[rows], a[rows])
        if method.startswith("pool"):
            return pool(int(method.split()[1]))
        if method == "scan":
            return np.minimum.reduce([pool(k) for k in (1, 2, 3, 4)])
        keep = 1 - int(method.split()[1]) / 100; mu, a = self.expected(1, L)
        total, best = 0.0, np.full((len(rows), Y.shape[1]), -np.inf)
        for j in range(4):
            m, r = np.maximum(np.nan_to_num(mu[rows - j], nan=0.1), 0.1), 1 / np.maximum(a[rows - j], 1e-6)
            total = total + Y[rows - j] * np.log(keep) - (Y[rows - j] + r) * np.log((r + keep * m) / (r + m))
            best = np.maximum(best, total)
        return np.where(np.isnan(mu[rows]), 0.0, -best)


class Method:
    """A design on one city: its values on untouched data, ranked if asked, and on changed data."""

    def __init__(self, city: City, name: str):
        self.city, self.name = city, name; self.base = name.replace(", ranked", ""); self.ranked = name.endswith("ranked")
        self.first = 8; n = len(city.X)
        self.raw = np.full(city.X.shape, np.nan); self.raw[self.first:] = city.statistic(self.base, np.arange(self.first, n), city.X)
        if self.ranked:
            ready = 34 if "L=26" in name else 16
            self.ref = [np.sort(self.raw[max(ready, t - 52):t].ravel()) if t - ready >= 8 else None for t in range(n)]
        self.clean = self.rank(np.arange(self.first, n), self.raw[self.first:])
        self.clean = np.vstack([np.full((self.first, city.X.shape[1]), np.inf), self.clean])

    def rank(self, rows, s):
        if not self.ranked:
            return s
        return np.array([np.searchsorted(self.ref[t], v, side="right") / len(self.ref[t]) if self.ref[t] is not None else np.ones(len(v)) for t, v in zip(rows, s)])

    def alerts_per_week(self, rows, cut) -> float:
        return alerts(self.clean[rows] <= cut).sum() / len(rows)

    def cutoff(self, rows, budget=BUDGET) -> float:
        """Largest cutoff that keeps new alerts within budget on these weeks."""
        v = np.unique(self.clean[rows]); lo, hi = 0, len(v) - 1
        if self.alerts_per_week(rows, v[0]) > budget:
            return float(np.nextafter(v[0], -np.inf))
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.alerts_per_week(rows, v[mid]) <= budget: lo = mid
            else: hi = mid - 1
        return float(v[lo])

    def detect(self, rows, cut, q, draws) -> np.ndarray:
        """Share of draws detected, by weeks since the start: shape (HORIZON, starts, wards)."""
        rng = np.random.default_rng(SEED); X = self.city.X.astype(int)
        starts = rows[:-(HORIZON - 1)]; out = np.zeros((HORIZON, len(starts), X.shape[1]))
        for i, s in enumerate(starts):
            span = np.arange(s, s + HORIZON); fresh = ~(self.clean[s - 1] <= cut)
            for _ in range(draws):
                Y = self.city.X.copy(); Y[span] = rng.binomial(X[span], 1 - q)
                hit = self.rank(span, self.city.statistic(self.base, span, Y)) <= cut
                out[:, i] += np.logical_or.accumulate(hit, 0) & fresh
        return out / draws


def alerts(flag: np.ndarray) -> np.ndarray:
    """New alerts when a ward is muted for MUTE weeks after each one."""
    out = np.zeros_like(flag); quiet = np.zeros(flag.shape[1], int)
    for t in range(len(flag)):
        out[t] = flag[t] & (quiet == 0); quiet = np.where(out[t], MUTE, np.maximum(quiet - 1, 0))
    return out


def years(w: pd.DataFrame, *ys) -> np.ndarray:
    end = w.index + pd.Timedelta(days=6)
    return np.flatnonzero(w.index.year.isin(ys) & (end.year == w.index.year))


def select(args):
    w = series(args.data, 2024); city = City(w.to_numpy()); tune, choose = years(w, 2021, 2022, 2023), years(w, 2024)
    rows = []
    for name in (args.designs or [CURRENT, *DESIGNS]):
        m = Method(city, name); cut = m.cutoff(tune)
        rows.append({"design": name, "alerts_per_week_2021_2023": m.alerts_per_week(tune, cut), "alerts_per_week_2024": m.alerts_per_week(choose, cut),
                     "chance_level_2024": m.detect(choose, cut, 0.0, 1)[-1].mean(),
                     **{f"detected_{int(q * 100)}pct_2024": m.detect(choose, cut, q, 3)[-1].mean() for q in DROPS}})
    return pd.DataFrame(rows)


def finish_selection(t: pd.DataFrame, out: Path) -> str:
    t = t.sort_values("detected_50pct_2024", ascending=False); t.to_csv(out / "selection_2024.csv", index=False)
    ok = t[(t.design != CURRENT) & (t.alerts_per_week_2024 <= LIMIT)]
    chosen = ok.design.iloc[0]; (out / "chosen.json").write_text(json.dumps({"chosen": chosen, "chosen_on": 2024, "limit_alerts_per_week": LIMIT}, indent=2))
    return chosen


def test(args, chosen: str) -> dict:
    w = series(args.data, 2025, args.channels); city = City(w.to_numpy()); past, now = years(w, 2021, 2022, 2023, 2024), years(w, 2025)
    size = city.expected(1, 26)[0][now[:-(HORIZON - 1)]]; rows, speed, vol, keep = [], [], [], {}
    plans = [(chosen, chosen, None), (CURRENT, CURRENT, None), ("current rule as in the app (p < 0.01)", CURRENT, np.nextafter(0.01, 0)),
             (chosen + " [matched on 2025]", chosen, "match"), (CURRENT + " [matched on 2025]", CURRENT, "match")]
    made = {n: Method(city, n) for n in (chosen, CURRENT)}
    for label, name, cut in plans:
        m = made[name]; cut = m.cutoff(past) if cut is None else m.cutoff(now) if cut == "match" else cut
        r = {"method": label, "cutoff": cut, "alerts_per_week_2025": m.alerts_per_week(now, cut), "chance_level": m.detect(now, cut, 0.0, 1)[-1].mean()}
        for q in DROPS:
            h = m.detect(now, cut, q, 10); r[f"detected_{int(q * 100)}pct_in_4_weeks"] = h[-1].mean()
            if np.isclose(q, 0.5):
                keep[label] = h[-1]; speed.append({"method": label, **{f"within_{i + 1}_weeks": h[i].mean() for i in range(HORIZON)}})
                for lo, hi in ((0, 5), (5, 10), (10, 20), (20, np.inf)):
                    k = (size >= lo) & (size < hi)
                    vol.append({"method": label, "expected_per_week": f"{lo}+" if np.isinf(hi) else f"{lo} to {hi}", "cases": int(k.sum()), "detected_50pct": h[-1][k].mean() if k.any() else np.nan})
        rows.append(r)
    rng = np.random.default_rng(SEED); ci = []
    for a, b in ((chosen, CURRENT), (chosen, plans[2][0]), (plans[3][0], plans[4][0])):
        d = keep[a] - keep[b]; T, D = d.shape
        boot = [d[np.ix_(rng.integers(0, T, T), rng.integers(0, D, D))].mean() for _ in range(2000)]
        ci.append({"comparison": f"{a} minus {b}", "difference_50pct": d.mean(), "ci_low": np.percentile(boot, 2.5), "ci_high": np.percentile(boot, 97.5)})
    return {"test": rows, "speed": speed, "by_ward_size": vol, "differences": ci}


def report(out: Path, chosen: str) -> None:
    text = f"""# A reporting-drop alert for small wards

**SEMI-SYNTHETIC: real Bengaluru counts with artificial 4-week drops.** The protocol is at the top of `ml/small_wards.py`.
Source data: V. Mathew, [bbmp-citizen-grievances](https://github.com/Vonter/bbmp-citizen-grievances), Open Database License 1.0. Seed {SEED}.

Chosen on 2024: **{chosen}**. Tested once on 2025.
"""
    heads = {"test": "Detection and workload", "differences": "Differences in 50% drops detected (95% bootstrap over weeks and wards)",
             "speed": "How soon a 50% drop is detected", "by_ward_size": "By ward size"}
    for ch in ("all", "resident"):
        p = out / f"test_2025_{ch}.json"
        if p.exists():
            r = json.loads(p.read_text()); text += f"\n## 2025, {'all channels' if ch == 'all' else 'helpline, app and WhatsApp only'}\n"
            for k, h in heads.items():
                t = pd.DataFrame(r[k]); t.to_csv(out / f"{k}_{ch}.csv", index=False); text += f"\n### {h}\n\n{md_table(t)}\n"
    text += f"\n## Selection on 2024\n\n{md_table(pd.read_csv(out / 'selection_2024.csv'))}\n"
    (out / "REPORT.md").write_text(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["select", "test"], required=True); ap.add_argument("--data", default="data/bengaluru.csv.gz")
    ap.add_argument("--out", default="results/small_wards"); ap.add_argument("--channels", choices=["all", "resident"], default="all")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args(argv); a.data, out = project_path(a.data), project_path(a.out); out.mkdir(parents=True, exist_ok=True)
    if bengaluru.digest(a.data) != bengaluru.SHA256:
        raise SystemExit("input does not match the pinned version")
    if a.stage == "select":
        from concurrent.futures import ProcessPoolExecutor
        from copy import copy
        names = [CURRENT, *DESIGNS]; parts = []
        for i in range(a.jobs):
            p = copy(a); p.designs = names[i::a.jobs]; parts.append(p)
        with ProcessPoolExecutor(a.jobs) as ex:
            t = pd.concat(ex.map(select, parts))
        print("chosen:", finish_selection(t, out)); print(pd.read_csv(out / "selection_2024.csv").to_string())
    else:
        chosen = json.loads((out / "chosen.json").read_text())["chosen"]
        project_path(out / f"test_2025_{a.channels}.json").write_text(json.dumps(test(a, chosen), indent=2, default=float)); report(out, chosen)


if __name__ == "__main__":
    main()
