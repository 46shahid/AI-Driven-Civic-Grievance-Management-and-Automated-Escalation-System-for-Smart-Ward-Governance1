"""Ward equity: reporting drops ("silent wards") and service outcomes, from this installation's own data.

Same method as ml/silent.py: this week's count is compared with the ward's previous 8 weeks, scaled by
how reporting changed in all other wards, using a negative-binomial lower tail. A drop can mean fewer
problems or less reporting, so a flag is a prompt for outreach and never a proven finding.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median

from scipy.stats import nbinom, poisson
from sqlalchemy.orm import Session

from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment
from app.models.escalation import Escalation
from app.models.ward import Ward

WEEKS = 8
MIN_EXPECTED = 5.0   # below this a drop cannot be told from chance
ALARM_P = 0.01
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


def ward_equity(db: Session, now: datetime | None = None, department_id: int | None = None) -> dict:
    now = now or datetime.utcnow()
    q = db.query(Complaint.id, Complaint.ward_id, Complaint.created_at, Complaint.resolved_at, Complaint.status).filter(Complaint.ward_id.isnot(None))
    if department_id is not None:
        q = q.filter(Complaint.department_id == department_id)
    rows = q.all()
    weekly = defaultdict(lambda: [0] * (WEEKS + 1))
    for c in rows:
        age = (now - c.created_at) // timedelta(days=7)
        if 0 <= age <= WEEKS:
            weekly[c.ward_id][WEEKS - age] += 1
    total = [sum(w[i] for w in weekly.values()) for i in range(WEEKS + 1)]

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
    for w in db.query(Ward).order_by(Ward.ward_number).all():
        own = weekly[w.id]
        n = len(late[w.id])
        wards.append({
            "wardId": w.id, "wardNumber": w.ward_number, "name": w.name, "zone": w.zone, "weekly": list(own),
            **reporting_signal(own, [t - o for t, o in zip(total, own)]),
            "finished": n, "lateRate": round(sum(late[w.id]) / n, 3) if n >= MIN_OUTCOMES else None,
            "medianResolutionHours": round(median(hours[w.id]), 1) if len(hours[w.id]) >= MIN_OUTCOMES else None,
        })
    rates = [w["lateRate"] for w in wards if w["lateRate"] is not None]
    return {"wards": wards, "lateRateGap": round(max(rates) - min(rates), 3) if len(rates) > 1 else None,
            "weeksOfHistory": WEEKS, "minExpected": MIN_EXPECTED, "minOutcomes": MIN_OUTCOMES, "alarmP": ALARM_P}
