"""Complaints whose department has no officer: they wait, can be assigned by hand, and are picked up automatically."""
from helpers import register_and_login
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment
from app.models.department import Department
from app.models.user import User, UserRole

BODY = {"title": "Stray cattle blocking market road", "description": "A group of stray cattle sits on the market road every evening",
        "category": "Stray Animals", "severity": "MEDIUM", "safety_risk": False, "location": {"latitude": 17.38, "longitude": 78.48}}


def _admin(client):
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.email == "wait_admin@test.com").first():
            db.add(User(name="Wait Admin", email="wait_admin@test.com", password_hash=hash_password("Password1"), role=UserRole.ADMIN, is_active=True))
            db.commit()
    finally:
        db.close()
    tok = client.post("/api/auth/login", json={"email": "wait_admin@test.com", "password": "Password1"}).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _general_dept(db):
    d = db.query(Department).filter(Department.name == "General Civic Services").first()
    if not d:
        d = Department(name="General Civic Services"); db.add(d); db.commit(); db.refresh(d)
    return d


def _waiting_complaint(client, email):
    db = SessionLocal()
    try:
        dept = _general_dept(db)
        for u in db.query(User).filter(User.role == UserRole.OFFICER, User.department_id == dept.id).all():
            u.is_active = False  # make sure the department has no active officer
        db.commit()
    finally:
        db.close()
    tok = register_and_login(client, email)
    data = client.post("/api/complaints", json=BODY, headers={"Authorization": f"Bearer {tok}"}).json()["data"]
    return data["id"]


def test_complaint_waits_when_department_has_no_officer(client):
    cid = _waiting_complaint(client, "wait_cit1@test.com")
    db = SessionLocal()
    try:
        c = db.get(Complaint, cid)
        assert c.status in (ComplaintStatus.SUBMITTED, ComplaintStatus.AI_ANALYZED)
        assert db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == cid).count() == 0
    finally:
        db.close()


def test_admin_assigns_waiting_complaint_to_chosen_officer(client):
    cid = _waiting_complaint(client, "wait_cit2@test.com")
    h = _admin(client)
    db = SessionLocal()
    try:
        other = db.query(Department).filter(Department.name != "General Civic Services").first() or Department(name="Roads & Infrastructure")
        db.add(other); db.flush()
        off = User(name="Borrowed Officer", email="borrowed_officer@test.com", password_hash=hash_password("Password1"),
                   role=UserRole.OFFICER, department_id=other.id, is_active=True)
        db.add(off); db.commit(); off_id, other_id = off.id, other.id
    finally:
        db.close()
    listed = client.get(f"/api/complaints/{cid}/assignable-officers", headers=h).json()["data"]
    assert any(o["id"] == off_id for o in listed["officers"])
    r = client.post(f"/api/complaints/{cid}/assign", json={"officer_id": off_id}, headers=h)
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        c = db.get(Complaint, cid)
        a = db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == cid).one()
        assert c.status == ComplaintStatus.ASSIGNED and a.assigned_to == off_id and c.department_id == other_id
        assert a.resolution_deadline is not None
    finally:
        db.close()
    # a second manual assignment is refused: reassign exists for that
    assert client.post(f"/api/complaints/{cid}/assign", json={"officer_id": off_id}, headers=h).status_code == 400


def test_new_officer_picks_up_waiting_complaints(client):
    cid = _waiting_complaint(client, "wait_cit3@test.com")
    h = _admin(client)
    db = SessionLocal()
    try:
        dept_id = _general_dept(db).id
    finally:
        db.close()
    r = client.post("/api/admin/users", headers=h, json={"name": "New General Officer", "email": "new_general@test.com",
                                                          "password": "Password1", "role": "OFFICER", "department_id": dept_id})
    assert r.status_code == 200, r.text
    assert "waiting complaint" in r.json()["message"]
    db = SessionLocal()
    try:
        assert db.get(Complaint, cid).status == ComplaintStatus.ASSIGNED
    finally:
        db.close()


def test_citizen_cannot_assign(client):
    cid = _waiting_complaint(client, "wait_cit4@test.com")
    tok = register_and_login(client, "wait_cit5@test.com")
    assert client.post(f"/api/complaints/{cid}/assign", json={}, headers={"Authorization": f"Bearer {tok}"}).status_code == 403
