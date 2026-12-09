"""Tests for predictive SLA-breach risk and early warning."""
from datetime import datetime, timedelta

from helpers import register_and_login
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.complaint import Complaint, ComplaintStatus, Severity
from app.models.complaint_assignment import ComplaintAssignment, AssignmentStatus
from app.models.escalation import Escalation
from app.models.user import User, UserRole
from app.services import sla_risk_service as risk
from app.services.settings_service import set_setting

COMPLAINT = {"title": "Blocked drain on main road", "description": "Drain overflowing near the market for two days",
             "category": "Drainage", "severity": "HIGH", "safety_risk": False,
             "location": {"latitude": 17.385, "longitude": 78.486}}


def _post(client, token, body=COMPLAINT):
    r = client.post("/api/complaints", json=body, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _history(db, n_per_cat=80):
    """Synthetic history: 'RiskyCat' complaints always miss the deadline, 'SafeCat' never do."""
    citizen = db.query(User).first()
    start = datetime.utcnow() - timedelta(days=60)
    for i in range(n_per_cat * 2):
        cat = "RiskyCat" if i % 2 else "SafeCat"
        t = start + timedelta(hours=6 * i)
        c = Complaint(citizen_id=citizen.id, title=f"hist {i}", description="history", category=cat,
                      severity=Severity.MEDIUM, status=ComplaintStatus.RESOLVED, created_at=t, priority_score=50.0,
                      resolved_at=t + timedelta(hours=60 if cat == "RiskyCat" else 10))
        db.add(c); db.flush()
        db.add(ComplaintAssignment(complaint_id=c.id, assigned_to=citizen.id, assigned_at=t,
                                   assignment_status=AssignmentStatus.RESOLVED,
                                   acknowledgement_deadline=t + timedelta(hours=6),
                                   resolution_deadline=t + timedelta(hours=24)))
    db.commit()


def test_new_complaint_gets_a_breach_risk(client):
    token = register_and_login(client, "risk_citizen@test.com")
    data = _post(client, token)
    assert 0.0 <= data["breach_risk"] <= 1.0
    assert data["breach_risk_method"] in ("prior", "type-lookup", "gradient-boosting")


def test_model_learns_from_history_and_ranks_categories():
    db = SessionLocal()
    try:
        _history(db)
        summary = risk.train(db)
        assert summary["method"] == "gradient-boosting"
        assert summary["labelledComplaints"] >= 160 and summary["holdoutRocAuc"] > 0.9
        now = datetime.utcnow()
        citizen = db.query(User).first()
        hi = Complaint(citizen_id=citizen.id, title="t", description="d", category="RiskyCat", created_at=now, priority_score=50.0)
        lo = Complaint(citizen_id=citizen.id, title="t", description="d", category="SafeCat", created_at=now, priority_score=50.0)
        assert risk.score(db, hi)[0] > 0.8 > 0.2 > risk.score(db, lo)[0]
    finally:
        db.close()


def test_breach_labels():
    db = SessionLocal()
    try:
        late = db.query(Complaint).filter(Complaint.category == "RiskyCat").first()
        on_time = db.query(Complaint).filter(Complaint.category == "SafeCat").first()
        assert risk.breach_label(db, late) == 1 and risk.breach_label(db, on_time) == 0
    finally:
        db.close()


def test_high_risk_complaint_is_flagged_early_without_changing_status(client):
    db = SessionLocal()
    try:
        set_setting(db, "PREDICTIVE_ESCALATION_THRESHOLD", "0.0")
    finally:
        db.close()
    try:
        token = register_and_login(client, "risk_citizen2@test.com")
        data = _post(client, token)
        db = SessionLocal()
        try:
            esc = db.query(Escalation).filter(Escalation.complaint_id == data["id"]).all()
            assert len(esc) == 1 and risk.EARLY_WARNING_TAG in esc[0].reason
            c = db.get(Complaint, data["id"])
            assert c.status != ComplaintStatus.ESCALATED
            assert risk.breach_label(db, c) is None  # an early warning is not a missed deadline
        finally:
            db.close()
    finally:
        db = SessionLocal()
        try:
            set_setting(db, "PREDICTIVE_ESCALATION_THRESHOLD", "0.70")
        finally:
            db.close()


def test_sla_risk_overview_requires_staff_and_works_for_admin(client):
    token = register_and_login(client, "risk_citizen3@test.com")
    assert client.get("/api/analytics/sla-risk", headers={"Authorization": f"Bearer {token}"}).status_code == 403
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.email == "risk_admin@test.com").first():
            db.add(User(name="Risk Admin", email="risk_admin@test.com", password_hash=hash_password("Password1"),
                        role=UserRole.ADMIN, is_active=True))
            db.commit()
    finally:
        db.close()
    admin = client.post("/api/auth/login", json={"email": "risk_admin@test.com", "password": "Password1"}).json()["data"]["access_token"]
    h = {"Authorization": f"Bearer {admin}"}
    r = client.post("/api/analytics/sla-risk/retrain", headers=h)
    assert r.status_code == 200 and r.json()["data"]["model"]["method"] == "gradient-boosting"
    r = client.get("/api/analytics/sla-risk", headers=h)
    assert r.status_code == 200
    body = r.json()["data"]
    assert body["threshold"] == 0.70 and isinstance(body["topOpen"], list)
