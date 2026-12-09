"""Citizen confirms a fix (close) or reports it is not fixed (reopen)."""
from datetime import datetime, timedelta

from helpers import register_and_login
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment, AssignmentStatus
from app.models.department import Department
from app.models.user import User, UserRole
from app.services.sla_risk_service import breach_label

BODY = {"title": "Pothole outside the school gate", "description": "Deep pothole outside the school gate, cars swerving",
        "category": "Pothole", "severity": "MEDIUM", "safety_risk": False, "location": {"latitude": 17.38, "longitude": 78.48}}


def _setup(client, email):
    """A citizen's complaint, assigned to an officer and in progress."""
    citizen = register_and_login(client, email)
    cid = client.post("/api/complaints", json=BODY, headers={"Authorization": f"Bearer {citizen}"}).json()["data"]["id"]
    db = SessionLocal()
    try:
        dept = db.query(Department).first() or Department(name="Roads & Infrastructure")
        db.add(dept); db.flush()
        off = db.query(User).filter(User.email == "close_officer@test.com").first()
        if not off:
            off = User(name="Officer", email="close_officer@test.com", password_hash=hash_password("Password1"),
                       role=UserRole.OFFICER, department_id=dept.id, is_active=True)
            db.add(off); db.flush()
        db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == cid).delete()
        now = datetime.utcnow()
        db.add(ComplaintAssignment(complaint_id=cid, assigned_to=off.id, assigned_at=now, assignment_status=AssignmentStatus.IN_PROGRESS,
                                   acknowledgement_deadline=now + timedelta(hours=6), acknowledged_at=now,
                                   resolution_deadline=now + timedelta(hours=48)))
        c = db.get(Complaint, cid); c.status = ComplaintStatus.IN_PROGRESS
        db.commit()
    finally:
        db.close()
    officer = client.post("/api/auth/login", json={"email": "close_officer@test.com", "password": "Password1"}).json()["data"]["access_token"]
    return cid, {"Authorization": f"Bearer {citizen}"}, {"Authorization": f"Bearer {officer}"}


def _status(cid):
    db = SessionLocal()
    try:
        return db.get(Complaint, cid).status
    finally:
        db.close()


def test_citizen_cannot_close_before_resolution_and_can_after(client):
    cid, cit, off = _setup(client, "close_citizen@test.com")
    assert client.post(f"/api/complaints/{cid}/close", headers=cit).status_code == 400
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "Pothole filled and levelled"}, headers=off).status_code == 200
    assert client.post(f"/api/complaints/{cid}/close", headers=cit).status_code == 200
    assert _status(cid) == ComplaintStatus.CLOSED


def test_reopen_sends_it_back_and_officer_can_resolve_again(client):
    cid, cit, off = _setup(client, "reopen_citizen@test.com")
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "Filled"}, headers=off).status_code == 200
    assert client.post(f"/api/complaints/{cid}/reopen", json={"reason": "no"}, headers=cit).status_code == 422  # reason too short
    r = client.post(f"/api/complaints/{cid}/reopen", json={"reason": "The filling sank after one day of rain"}, headers=cit)
    assert r.status_code == 200 and _status(cid) == ComplaintStatus.IN_PROGRESS
    db = SessionLocal()
    try:
        c = db.get(Complaint, cid)
        assert c.resolved_at is None and breach_label(db, c) == 1  # a reopened complaint counts as a missed service level
    finally:
        db.close()
    # the officer resolves again (the old resolution is replaced, not duplicated), then the citizen confirms
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "Re-laid with hot mix asphalt"}, headers=off).status_code == 200
    assert client.get(f"/api/complaints/{cid}/resolution", headers=cit).json()["data"]["description"] == "Re-laid with hot mix asphalt"
    assert client.post(f"/api/complaints/{cid}/close", headers=cit).status_code == 200


def test_other_citizen_cannot_reopen(client):
    cid, cit, off = _setup(client, "owner_citizen@test.com")
    client.post(f"/api/complaints/{cid}/resolve", json={"description": "Fixed"}, headers=off)
    stranger = register_and_login(client, "stranger_citizen@test.com")
    r = client.post(f"/api/complaints/{cid}/reopen", json={"reason": "Not my complaint but reopening"},
                    headers={"Authorization": f"Bearer {stranger}"})
    assert r.status_code == 403
