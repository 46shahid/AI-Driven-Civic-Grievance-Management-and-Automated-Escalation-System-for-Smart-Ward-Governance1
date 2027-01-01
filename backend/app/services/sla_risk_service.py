"""
Predictive SLA-breach risk (the paper's RQ1/RQ2, inside the running app).

At submission time every complaint gets a breach risk in [0, 1]: the estimated
probability that it will miss its resolution target. The model is learned from
this installation's own history, using only information known when a
complaint is created (category, department, ward, severity, safety flag,
priority score, hour, day of week, department workload and recent same-category
volume).

Two methods, chosen automatically:
  * "gradient-boosting": HistGradientBoostingClassifier, used once there are at
    least MIN_LABELLED labelled complaints with MIN_PER_CLASS of each outcome.
  * "type-lookup": the smoothed historical breach rate of the complaint's
    category (and department). The NYC 311 study found this simple lookup to be
    a strong baseline for small daily review budgets, so it is also the
    fallback while history is short. With no history at all it returns the
    prior PRIOR_BREACH_RATE.

If risk >= PREDICTIVE_ESCALATION_THRESHOLD (admin setting) the complaint is
flagged early to the Department Head, without changing its workflow status.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from math import factorial

import numpy as np
from sqlalchemy.orm import Session

from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment
from app.models.escalation import Escalation, EscalationStatus

logger = logging.getLogger("civicai.sla_risk")

MIN_LABELLED = 120
MIN_PER_CLASS = 15
SMOOTHING_M = 20.0
PRIOR_BREACH_RATE = 0.27  # breach rate of the NYC 311 Brooklyn 2025 test period
EARLY_WARNING_TAG = "Predictive early warning"
CLOSED_STATES = (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED)
SEVERITY_NUM = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
CAT_COLS = ["category", "department", "ward"]
NUM_COLS = ["severity", "safety", "priority_score", "hour", "dow", "dept_open", "cat_recent_7d"]


def _enum_val(x):
    return getattr(x, "value", x)


@dataclass
class RiskModel:
    method: str = "prior"
    trained_at: datetime | None = None
    n_labelled: int = 0
    n_breached: int = 0
    holdout_auc: float | None = None
    overall_rate: float = PRIOR_BREACH_RATE
    cat_rate: dict = field(default_factory=dict)
    cat_dept_rate: dict = field(default_factory=dict)
    cat_counts: dict = field(default_factory=dict)
    gb: object | None = None
    vocab: dict = field(default_factory=dict)
    background: np.ndarray | None = None  # reference complaints for explanations

    def summary(self) -> dict:
        return {
            "method": self.method,
            "trainedAt": self.trained_at.isoformat() if self.trained_at else None,
            "labelledComplaints": self.n_labelled,
            "breachedComplaints": self.n_breached,
            "historicalBreachRate": round(self.overall_rate, 3),
            "holdoutRocAuc": round(self.holdout_auc, 3) if self.holdout_auc is not None else None,
        }


_model = RiskModel()
_lock = threading.Lock()


# ---------------------------------------------------------------- labels
def breach_label(db: Session, c: Complaint, now: datetime | None = None) -> int | None:
    """1 = missed its target (late, deadline-escalated or reopened), 0 = resolved in time, None = not known yet."""
    now = now or datetime.utcnow()
    from app.models.status_history import StatusHistory
    if db.query(StatusHistory).filter(StatusHistory.complaint_id == c.id, StatusHistory.status == "COMPLAINT_REOPENED").first():
        return 1  # the citizen said the first fix did not work: the service level was not met
    escalations = db.query(Escalation).filter(Escalation.complaint_id == c.id).all()
    if any(EARLY_WARNING_TAG not in (e.reason or "") for e in escalations):
        return 1  # deadline-based escalation fired: the service level was missed
    a = (
        db.query(ComplaintAssignment)
        .filter(ComplaintAssignment.complaint_id == c.id)
        .order_by(ComplaintAssignment.assigned_at.desc())
        .first()
    )
    deadline = a.resolution_deadline if a else None
    if c.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED) and c.resolved_at:
        if deadline is None:
            return None
        return int(c.resolved_at > deadline)
    if deadline is not None and now > deadline and c.status not in CLOSED_STATES:
        return 1
    return None


# ---------------------------------------------------------------- features
def features(db: Session, c: Complaint) -> dict:
    t = c.created_at or datetime.utcnow()
    dept_open = 0
    if c.department_id:
        dept_open = (
            db.query(Complaint)
            .filter(
                Complaint.department_id == c.department_id,
                Complaint.created_at < t,
                Complaint.id != c.id,
                (Complaint.resolved_at.is_(None)) | (Complaint.resolved_at > t),
            )
            .count()
        )
    cat_recent = (
        db.query(Complaint)
        .filter(Complaint.category == c.category, Complaint.created_at < t,
                Complaint.created_at >= t - timedelta(days=7), Complaint.id != c.id)
        .count()
    )
    return {
        "category": c.category or "Other",
        "department": str(c.department_id or "none"),
        "ward": str(c.ward_id or "none"),
        "severity": SEVERITY_NUM.get(_enum_val(c.severity), 1),
        "safety": int(bool(c.safety_risk)),
        "priority_score": float(c.priority_score or 0.0),
        "hour": t.hour,
        "dow": t.weekday(),
        "dept_open": dept_open,
        "cat_recent_7d": cat_recent,
    }


def _encode(rows: list[dict], vocab: dict) -> np.ndarray:
    X = np.zeros((len(rows), len(CAT_COLS) + len(NUM_COLS)), dtype=float)
    for i, r in enumerate(rows):
        for j, col in enumerate(CAT_COLS):
            X[i, j] = vocab[col].get(r[col], len(vocab[col]))  # unseen -> its own code
        for k, col in enumerate(NUM_COLS):
            X[i, len(CAT_COLS) + k] = r[col]
    return X


# ---------------------------------------------------------------- training
def train(db: Session) -> dict:
    """(Re)learn the risk model from this installation's history."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score

    now = datetime.utcnow()
    rows, ys, times = [], [], []
    for c in db.query(Complaint).order_by(Complaint.created_at).all():
        y = breach_label(db, c, now)
        if y is None:
            continue
        rows.append(features(db, c)); ys.append(y); times.append(c.created_at)

    m = RiskModel(trained_at=now, n_labelled=len(ys), n_breached=int(sum(ys)))
    if ys:
        m.overall_rate = (sum(ys) + SMOOTHING_M * PRIOR_BREACH_RATE) / (len(ys) + SMOOTHING_M)
        m.method = "type-lookup"
        agg, agg2 = {}, {}
        for r, y in zip(rows, ys):
            agg.setdefault(r["category"], []).append(y)
            agg2.setdefault((r["category"], r["department"]), []).append(y)
        sm = lambda v, prior: (sum(v) + SMOOTHING_M * prior) / (len(v) + SMOOTHING_M)
        m.cat_rate = {k: sm(v, m.overall_rate) for k, v in agg.items()}
        m.cat_counts = {k: (sum(v), len(v)) for k, v in agg.items()}
        m.cat_dept_rate = {k: sm(v, m.cat_rate[k[0]]) for k, v in agg2.items()}

    pos, neg = sum(ys), len(ys) - sum(ys)
    if len(ys) >= MIN_LABELLED and min(pos, neg) >= MIN_PER_CLASS:
        vocab = {col: {v: i for i, v in enumerate(sorted({r[col] for r in rows}))} for col in CAT_COLS}
        X, y = _encode(rows, vocab), np.array(ys)
        cut = int(len(y) * 0.8)  # time-ordered holdout, as in the paper
        mk = lambda: HistGradientBoostingClassifier(
            learning_rate=0.06, max_iter=200, max_leaf_nodes=16, random_state=42,
            categorical_features=list(range(len(CAT_COLS))))
        if len(set(y[cut:])) == 2 and len(set(y[:cut])) == 2:
            m.holdout_auc = float(roc_auc_score(y[cut:], mk().fit(X[:cut], y[:cut]).predict_proba(X[cut:])[:, 1]))
        m.gb, m.vocab, m.method = mk().fit(X, y), vocab, "gradient-boosting"
        m.background = X[np.random.default_rng(42).choice(len(X), min(30, len(X)), replace=False)]

    global _model
    with _lock:
        _model = m
    logger.info("SLA risk model trained: %s", m.summary())
    return m.summary()


def model_summary() -> dict:
    return _model.summary()


# ---------------------------------------------------------------- scoring
def score(db: Session, c: Complaint) -> tuple[float, str, str]:
    """Return (risk, method, short explanation)."""
    m = _model
    f = features(db, c)
    if m.method == "gradient-boosting" and m.gb is not None:
        p = float(m.gb.predict_proba(_encode([f], m.vocab))[0, 1])
        note = (f"Learned from {m.n_labelled} past complaints; department has {f['dept_open']} open, "
                f"{f['cat_recent_7d']} '{f['category']}' reports in the last 7 days.")
        return p, m.method, note
    if m.method == "type-lookup":
        p = m.cat_dept_rate.get((f["category"], f["department"]), m.cat_rate.get(f["category"], m.overall_rate))
        b, n = m.cat_counts.get(f["category"], (0, 0))
        note = f"'{f['category']}': {b} of {n} past complaints missed their target (smoothed)."
        return float(p), m.method, note
    return PRIOR_BREACH_RATE, "prior", "No history yet; using the prior breach rate."


def shapley(predict, x: np.ndarray, background: np.ndarray) -> tuple[np.ndarray, float]:
    """Exact interventional Shapley values (the quantity SHAP estimates) by enumerating all 2^d feature sets.

    Returns (values, base), with base + values.sum() == predict(x).
    """
    d = len(x)
    masks = (np.arange(2 ** d)[:, None] >> np.arange(d)) & 1 == 1
    grid = np.where(masks[:, None, :], x, background[None])
    v = predict(grid.reshape(-1, d)).reshape(len(masks), len(background)).mean(1)
    size = masks.sum(1)
    weight = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    phi = np.zeros(d)
    for j in range(d):
        without = np.flatnonzero(~masks[:, j])
        phi[j] = (weight[size[without]] * (v[without | (1 << j)] - v[without])).sum()
    return phi, float(v[0])


def explain(db: Session, c: Complaint) -> dict:
    """Why the model gives this complaint its risk, in probability points against an average past complaint."""
    m = _model
    risk, method, note = score(db, c)
    out = {"risk": round(risk, 4), "method": method, "note": note, "baseline": None, "contributions": []}
    if m.gb is None or m.background is None:
        return out
    f = features(db, c)
    phi, base = shapley(lambda Z: m.gb.predict_proba(Z)[:, 1], _encode([f], m.vocab)[0], m.background)
    cols = CAT_COLS + NUM_COLS
    out["baseline"] = round(base, 4)
    out["contributions"] = [{"feature": cols[i], "value": f[cols[i]], "effect": round(float(phi[i]), 4)}
                            for i in np.argsort(-np.abs(phi))]
    return out


def apply_risk(db: Session, c: Complaint) -> float:
    """Score a new complaint, store the result and raise an early warning if needed."""
    from app.services.settings_service import get_setting, get_setting_float
    from app.services.audit_service import log_event
    from app.services.notification_service import notify
    from app.models.user import User, UserRole

    risk, method, note = score(db, c)
    c.breach_risk, c.breach_risk_method = round(risk, 4), method
    db.commit()
    log_event(db, c.id, "SLA_RISK_SCORED", f"Predicted SLA-breach risk {risk:.0%} ({method}). {note}")

    enabled = str(get_setting(db, "PREDICTIVE_ESCALATION_ENABLED")).lower() in ("1", "true", "yes", "on")
    threshold = get_setting_float(db, "PREDICTIVE_ESCALATION_THRESHOLD")
    if not enabled or risk < threshold or c.status in CLOSED_STATES:
        return risk

    head = None
    if c.department_id:
        head = (db.query(User).filter(User.role == UserRole.DEPARTMENT_HEAD, User.department_id == c.department_id,
                                      User.is_active.is_(True)).first())
    db.add(Escalation(
        complaint_id=c.id, to_user_id=head.id if head else None,
        reason=f"{EARLY_WARNING_TAG}: predicted risk {risk:.0%} of missing the service target "
               f"(threshold {threshold:.0%}). {note}",
        escalated_at=datetime.utcnow(), status=EscalationStatus.OPEN,
    ))
    db.commit()
    log_event(db, c.id, "PREDICTIVE_ESCALATION", f"Flagged early to the Department Head: risk {risk:.0%} >= {threshold:.0%}.")
    if head:
        notify(db, head.id, "ESCALATION", "High SLA-breach risk",
               f"Complaint #{c.id} ({c.title}) has a {risk:.0%} predicted risk of missing its deadline.", complaint_id=c.id)
    return risk


def rescore_open(db: Session, only_missing: bool = False) -> int:
    """Store a fresh risk on open complaints (no new early warnings are raised)."""
    q = db.query(Complaint).filter(Complaint.status.notin_(CLOSED_STATES))
    if only_missing:
        q = q.filter(Complaint.breach_risk.is_(None))
    n = 0
    for c in q.all():
        risk, method, _ = score(db, c)
        c.breach_risk, c.breach_risk_method = round(risk, 4), method
        n += 1
    db.commit()
    return n
