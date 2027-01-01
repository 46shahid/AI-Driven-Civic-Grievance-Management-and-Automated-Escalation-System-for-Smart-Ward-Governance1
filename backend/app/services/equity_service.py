"""Ward equity: reporting drops ("silent wards") and service outcomes, from this installation's own data.

Two methods, both scaled by how reporting changed in all other wards:
- sustained (needs 47 earlier weeks): evidence for a halving of reports added up over the last 1 to 4 weeks. Same design and
  cutoff as tested in ml/small_wards.py, where it found more drops in small wards than the weekly method.
- weekly (shorter history): last week against the previous 8 weeks, as in ml/silent.py.
A drop can mean fewer problems or less reporting, so a flag is a prompt for outreach and never a proven finding.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median

import numpy as np
from scipy.stats import nbinom, poisson
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment
from app.models.escalation import Escalation
from app.models.ward import Ward

WEEKS = 8
MIN_EXPECTED = 5.0   # below this a drop cannot be told from chance
ALARM_P = 0.01
# Sustained method: fixed by the experiment in research_results/small_wards. Do not change one without rerunning it.
BASELINE, GUARD, SPREAD_WEEKS = 26, 4, 26   # baseline length, newest weeks left out of it, weeks used to estimate variation
MIN_HISTORY, MAX_HISTORY = 47, 61           # earlier weeks needed (the least tested), and the most the method can use
EVIDENCE_CUTOFF = 2.945283                  # log-likelihood ratio, set on Bengaluru 2021-2024 for about 2 alerts a week in 198 wards
MIN_OUTCOMES = 10    # finished complaints needed before a late rate is shown


def lower_tail(count: int, expected: float, alpha: float) -> float:
    """P(X <= count) with mean `expected` and variance expected + alpha * expected^2."""
    if alpha <= 1e-9:
        return float(poisson.cdf(count, expected))
    return float(nbinom.cdf(count, 1 / alpha, 1 / (1 + alpha * expected)))


def reporting_signal(own: list[int], rest: list[int]) -> dict:
    """own/rest: weekly counts, oldest first, the last entry being the week under test."""
    base, rest_base = sum(own[:-1]) / WEEKS, sum(rest[:-1]) / WEEKS
    expected = base * (rest[-1] / rest_base) if rest_base > 0 else base
    out = {"lastWeek": own[-1], "expected": round(expected, 1), "pValue": None}
    if expected < MIN_EXPECTED:
        return {**out, "signal": "insufficient_data"}
    alpha = max(sum(((x - base) ** 2 - base) for x in own[:-1]) / WEEKS / max(base, 1) ** 2, 0.0)
    p = lower_tail(own[-1], expected, alpha)
    return {**out, "pValue": round(p, 4), "signal": "reporting_drop" if p < ALARM_P else "normal"}


def sustained_signals(counts: np.ndarray) -> list[dict]:
    """One result per ward from weekly counts (weeks x wards, oldest first, the last row being last week)."""
    X = np.asarray(counts, float); n = len(X); rest = X.sum(1, keepdims=True) - X
    mu, over = np.full(X.shape, np.nan), np.zeros(X.shape)
    for t in range(BASELINE + GUARD - 1, n):
        past = slice(t - GUARD - BASELINE + 1, t - GUARD + 1)
        mu[t] = X[past].mean(0) * rest[t] / np.maximum(rest[past].mean(0), 1e-9)
        over[t] = (X[t] - mu[t]) ** 2 - mu[t]
    sq = np.nan_to_num(mu) ** 2
    evidence, possible, total, silent = (np.full(X.shape[1], -np.inf), np.full(X.shape[1], -np.inf), 0.0, 0.0)
    for t in range(n - 1, n - 5, -1):
        past = slice(max(t - GUARD - SPREAD_WEEKS + 1, 0), t - GUARD + 1)
        num, den = over[past].sum(0), sq[past].sum(0)
        alpha = (np.maximum(num / np.maximum(den, 1e-9), 0) + max(num.sum() / max(den.sum(), 1e-9), 0)) / 2
        m, r = np.maximum(mu[t], 0.1), 1 / np.maximum(alpha, 1e-6)
        none = -r * np.log((r + 0.5 * m) / (r + m))                     # evidence if nobody had reported
        total = total + X[t] * np.log(0.5) - (X[t] + r) * np.log((r + 0.5 * m) / (r + m))
        silent = silent + none
        evidence, possible = np.maximum(evidence, total), np.maximum(possible, silent)
    return [{"lastWeek": int(X[-1, d]), "expected": round(float(mu[-1, d]), 1), "pValue": None, "evidence": round(float(evidence[d]), 2),
             "signal": "insufficient_data" if possible[d] < EVIDENCE_CUTOFF else "reporting_drop" if evidence[d] >= EVIDENCE_CUTOFF else "normal"}
            for d in range(X.shape[1])]


def ward_equity(db: Session, now: datetime | None = None, department_id: int | None = None) -> dict:
    now = now or utcnow()
    q = db.query(Complaint.id, Complaint.ward_id, Complaint.created_at, Complaint.resolved_at, Complaint.status).filter(Complaint.ward_id.isnot(None))
    if department_id is not None:
        q = q.filter(Complaint.department_id == department_id)
    rows = q.all()
    ages = [(now - c.created_at) // timedelta(days=7) for c in rows]
    history = min(max(ages, default=0), MAX_HISTORY + 1)   # complete weeks, including last week; the oldest, partial one is left out
    span = max(history, WEEKS + 1)
    weekly = defaultdict(lambda: [0] * span)
    for c, age in zip(rows, ages):
        if 0 <= age < span:
            weekly[c.ward_id][span - 1 - age] += 1
    all_wards = db.query(Ward).order_by(Ward.ward_number).all()
    sustained = span > MIN_HISTORY and len(all_wards) > 1
    if sustained:
        signals = sustained_signals(np.array([weekly[w.id] for w in all_wards]).T)
    else:
        recent = [weekly[w.id][-(WEEKS + 1):] for w in all_wards]
        total = [sum(x) for x in zip(*recent)]
        signals = [reporting_signal(own, [t - o for t, o in zip(total, own)]) for own in recent]

    deadline = {a.complaint_id: a.resolution_deadline for a in
                db.query(ComplaintAssignment.complaint_id, ComplaintAssignment.resolution_deadline).order_by(ComplaintAssignment.id).all()}
    from app.services.sla_risk_service import EARLY_WARNING_TAG
    missed = {e.complaint_id for e in db.query(Escalation.complaint_id, Escalation.reason).all() if EARLY_WARNING_TAG not in (e.reason or "")}
    hours, late = defaultdict(list), defaultdict(list)
    for c in rows:
        if c.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED) and c.resolved_at:
            hours[c.ward_id].append((c.resolved_at - c.created_at).total_seconds() / 3600)
            if deadline.get(c.id) or c.id in missed:
                late[c.ward_id].append(c.id in missed or c.resolved_at > deadline[c.id])

    wards = []
    for w, signal in zip(all_wards, signals):
        n = len(late[w.id])
        wards.append({
            "wardId": w.id, "wardNumber": w.ward_number, "name": w.name, "zone": w.zone, "weekly": weekly[w.id][-(WEEKS + 1):],
            **signal,
            "finished": n, "lateRate": round(sum(late[w.id]) / n, 3) if n >= MIN_OUTCOMES else None,
            "medianResolutionHours": round(median(hours[w.id]), 1) if len(hours[w.id]) >= MIN_OUTCOMES else None,
        })
    rates = [w["lateRate"] for w in wards if w["lateRate"] is not None]
    return {"wards": wards, "lateRateGap": round(max(rates) - min(rates), 3) if len(rates) > 1 else None,
            "method": "sustained" if sustained else "weekly", "weeksAvailable": history, "weeksNeeded": MIN_HISTORY + 1,
            "weeksOfHistory": WEEKS, "minExpected": MIN_EXPECTED, "minOutcomes": MIN_OUTCOMES, "alarmP": ALARM_P}
