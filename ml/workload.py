"""SYNTHETIC simulation of officer assignment policies. No real officer data exists in this project.

Arrivals, effort and officers are invented; the numbers only compare policies under stated assumptions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def simulate(policy: str, seed: int, n=1500, officers=6, load=0.9) -> dict:
    rng = np.random.default_rng(seed)
    kind = rng.choice(3, n, p=[0.5, 0.35, 0.15])
    mean = np.array([2.0, 5.0, 14.0])[kind]           # hours of effort the system can estimate
    effort = mean * rng.lognormal(-0.18, 0.6, n)       # actual effort, unknown at assignment
    t = np.cumsum(rng.exponential(mean.mean() / (officers * load), n))
    due = np.array([48, 48, 96])[kind]
    free, queue, late, work = np.zeros(officers), [[] for _ in range(officers)], 0, np.zeros(officers)
    for i in range(n):
        for q in queue:
            while q and q[0][0] <= t[i]:
                q.pop(0)
        if policy == "round robin":
            o = i % officers
        elif policy == "fewest open (current)":
            o = min(range(officers), key=lambda k: len(queue[k]))
        else:
            o = min(range(officers), key=lambda k: sum(e for _, e in queue[k]))
        free[o] = max(free[o], t[i]) + effort[i]
        queue[o].append((free[o], mean[i])); work[o] += effort[i]
        late += free[o] - t[i] > due[i]
    return {"late_pct": 100 * late / n, "workload_cv": work.std() / work.mean()}


def run(seeds=range(40)) -> pd.DataFrame:
    rows = []
    for p in ("round robin", "fewest open (current)", "least expected effort"):
        r = pd.DataFrame([simulate(p, s) for s in seeds])
        rows.append({"policy": p, **r.mean().to_dict(), "late_pct_sd": r.late_pct.std(), "runs": len(r)})
    return pd.DataFrame(rows)
