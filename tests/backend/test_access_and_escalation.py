"""Access rules, escalation gaps, uploads, deletion and settings."""
import io
from datetime import datetime, timedelta

import numpy as np
import pytest
from PIL import Image
from sqlalchemy import event

from app.core.database import Base, SessionLocal, engine
from app.core.security import create_access_token, hash_password
from app.models import (Complaint, ComplaintAssignment, ComplaintDuplicate, ComplaintStatus, Department, Escalation,
                        EscalationStatus, User, UserRole, Ward)
from app.services import equity_service, sla_risk_service
from app.services.priority_service import recurrence
from app.workers.scheduler import check_resolution_deadlines

BODY = {"title": "Blocked storm drain", "description": "Storm drain blocked with silt beside the depot", "category": "Drainage",
        "severity": "HIGH", "safety_risk": True, "location": {"latitude": 17.301, "longitude": 78.401}}


@pytest.fixture(scope="module")
def people():
    """Two departments with an officer and head each, two citizens and an admin."""
    db = SessionLocal()
    out = {}
    try:
        depts = {}
        for name in ("Drainage", "Electrical"):
            depts[name] = db.query(Department).filter(Department.name == name).first() or Department(name=name)
            db.add(depts[name])
        db.flush()
        for key, role, dept in (("officer", UserRole.OFFICER, "Drainage"), ("officer_b", UserRole.OFFICER, "Drainage"), ("other_officer", UserRole.OFFICER, "Electrical"),
                                ("head", UserRole.DEPARTMENT_HEAD, "Drainage"), ("other_head", UserRole.DEPARTMENT_HEAD, "Electrical"),
                                ("citizen", UserRole.CITIZEN, None), ("citizen2", UserRole.CITIZEN, None), ("admin", UserRole.ADMIN, None)):
            u = User(name=key, email=f"acc_{key}@test.com", password_hash=hash_password("Password1"), role=role,
                     department_id=depts[dept].id if dept else None, is_active=True)
            db.add(u); db.flush()
            out[key] = {"Authorization": f"Bearer {create_access_token(str(u.id), role.value)}"}
            out[key + "_id"] = u.id
        db.commit()
    finally:
        db.close()
    yield out
    db = SessionLocal()  # other modules train the risk model on everything in the shared test database
    try:
        ids = [v for k, v in out.items() if k.endswith("_id")]
        complaints = [c for (c,) in db.query(Complaint.id).filter(Complaint.citizen_id.in_(ids))]
        for table in reversed(Base.metadata.sorted_tables):
            for column in table.columns:
                if any(f.column is Complaint.__table__.c.id for f in column.foreign_keys):
                    db.execute(table.delete().where(column.in_(complaints)))
        db.query(Complaint).filter(Complaint.id.in_(complaints)).delete()
        db.query(User).filter(User.id.in_(ids)).update({"is_active": False, "department_id": None})  # other records may still name them
        db.commit()
    finally:
        db.close()


def _new(client, people, who="citizen", **over):
    cid = client.post("/api/complaints", json={**BODY, **over}, headers=people[who]).json()["data"]["id"]
    db = SessionLocal()
    try:  # other test modules may have drainage officers too: pin the assignment
        a = db.query(ComplaintAssignment).filter_by(complaint_id=cid).one()
        a.assigned_to = people["officer_id"]
        db.commit()
    finally:
        db.close()
    return cid


def _overdue(cid, hours=1):
    db = SessionLocal()
    try:
        db.query(ComplaintAssignment).filter_by(complaint_id=cid).one().resolution_deadline = datetime.utcnow() - timedelta(hours=hours)
        db.commit()
        check_resolution_deadlines(db)
        return db.query(Escalation).filter(Escalation.complaint_id == cid, Escalation.reason.like("%resolve complaint%")).count()
    finally:
        db.close()


def _png(seed=0):
    px = np.random.default_rng(seed).integers(0, 255, (9, 9), dtype=np.uint8)
    buf = io.BytesIO(); Image.fromarray(px).resize((180, 180)).save(buf, "PNG")
    return buf.getvalue()


def _upload(client, who, data, name="photo.png", mime="image/png"):
    return client.post("/api/uploads/image", files={"file": (name, data, mime)}, headers=who)


def test_people_outside_the_complaint_cannot_read_or_change_it(client, people):
    cid = _new(client, people)
    for who in ("other_officer", "other_head", "citizen2"):
        h = people[who]
        for path in ("", "/assignment", "/acknowledgement", "/escalations", "/resolution"):
            assert client.get(f"/api/complaints/{cid}{path}", headers=h).status_code == 403, (who, path)
        assert client.put(f"/api/complaints/{cid}", json={"title": "changed"}, headers=h).status_code == 403
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "not mine"}, headers=people["other_officer"]).status_code == 403
    body = {"new_officer_id": people["other_officer_id"]}
    assert client.post(f"/api/complaints/{cid}/reassign", json=body, headers=people["other_head"]).status_code == 403
    assert client.get(f"/api/complaints/{cid}/assignment", headers=people["citizen"]).status_code == 200


def test_acknowledged_but_never_started_work_escalates_every_missed_deadline(client, people):
    cid = _new(client, people)
    assert client.post(f"/api/complaints/{cid}/acknowledge", json={}, headers=people["officer"]).status_code == 200
    assert _overdue(cid) == 1
    assert _overdue(cid) == 2  # the new deadline was missed as well


def test_escalated_complaint_can_still_be_resolved_and_its_escalations_close(client, people):
    cid = _new(client, people)
    client.post(f"/api/complaints/{cid}/acknowledge", json={}, headers=people["officer"])
    _overdue(cid)
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "Drain cleared"}, headers=people["officer"]).status_code == 200
    db = SessionLocal()
    try:
        assert {e.status for e in db.query(Escalation).filter_by(complaint_id=cid)} == {EscalationStatus.RESOLVED}
    finally:
        db.close()


def test_head_reassigns_an_escalated_complaint(client, people):
    cid = _new(client, people)
    client.post(f"/api/complaints/{cid}/acknowledge", json={}, headers=people["officer"])
    _overdue(cid)
    r = client.post(f"/api/complaints/{cid}/reassign", json={"new_officer_id": people["officer_b_id"]}, headers=people["head"])
    assert r.status_code == 200 and r.json()["data"]["assignment_status"] == "ASSIGNED"
    assert client.get(f"/api/complaints/{cid}", headers=people["officer_b"]).json()["data"]["complaint"]["status"] == "ASSIGNED"
    bad = client.post(f"/api/complaints/{cid}/reassign", json={"new_officer_id": people["citizen_id"]}, headers=people["head"])
    assert bad.status_code == 400


def test_status_endpoint_cannot_skip_the_resolution_record(client, people):
    cid = _new(client, people)
    assert client.post(f"/api/complaints/{cid}/status", json={"status": "RESOLVED"}, headers=people["officer"]).status_code == 400


def test_upload_trusts_file_content_only(client, people):
    assert _upload(client, people["citizen"], b"<script>alert(1)</script>", "x.html").status_code == 400
    r = _upload(client, people["citizen"], _png(), "evil.html")
    assert r.status_code == 200 and r.json()["data"]["url"].endswith(".png")


def test_reused_evidence_is_flagged(client, people):
    url = lambda seed: _upload(client, people["officer"], _png(seed)).json()["data"]["url"]
    def resolve(report, evidence):
        cid = _new(client, people, image_url=url(report))
        return client.post(f"/api/complaints/{cid}/resolve", json={"description": "Done", "evidence_url": url(evidence)}, headers=people["officer"]).json()["data"]["evidence_check"]
    assert resolve(101, 101) == "same_as_report"
    assert resolve(102, 103) == "no_reuse_found"
    assert resolve(104, 103) == "reused_evidence"


def test_delete_works_with_foreign_keys_enforced(client, people):
    """PostgreSQL enforces foreign keys; SQLite does so only when asked."""
    first, second = _new(client, people), _new(client, people, "citizen2")
    on = lambda con, _: con.execute("PRAGMA foreign_keys=ON") if engine.dialect.name == "sqlite" else None
    engine.dispose(); event.listen(engine, "connect", on)
    try:
        assert client.delete(f"/api/complaints/{first}", headers=people["citizen"]).status_code == 200
    finally:
        event.remove(engine, "connect", on); engine.dispose()
    db = SessionLocal()
    try:
        assert db.query(ComplaintDuplicate).filter_by(similar_complaint_id=first).count() == 0
        assert db.get(Complaint, second) is not None
    finally:
        db.close()


def test_one_person_repeating_a_complaint_does_not_raise_priority(client, people):
    at = {"location": {"latitude": 17.222, "longitude": 78.222}}
    score = lambda who: client.get(f"/api/complaints/{_new(client, people, who, **at)}/priority", headers=people[who]).json()["data"]["recurrence_score"]
    first = score("citizen")
    assert [score("citizen") for _ in range(3)] == [first] * 3
    assert score("citizen2") > first
    values = [recurrence(n) for n in range(6)]
    assert values == sorted(values) and values[0] == pytest.approx(0.3) and values[-1] < 1


def test_settings_are_validated(client, people):
    put = lambda k, v: client.put(f"/api/settings/{k}", json={"value": v}, headers=people["admin"]).status_code
    assert put("PREDICTIVE_ESCALATION_THRESHOLD", "1.5") == 400
    assert put("HIGH_RESOLUTION_HOURS", "soon") == 400
    assert put("AI_MODE", "live") == 400
    assert put("NOT_A_SETTING", "1") == 404
    assert put("HIGH_RESOLUTION_HOURS", "24") == 200


def test_analytics_endpoints(client, people):
    _new(client, people)
    month = datetime.utcnow().strftime("%Y-%m")
    assert client.get("/api/analytics/complaints", headers=people["admin"]).json()["data"]["monthlyTrend"][month] >= 1
    points = client.get("/api/analytics/locations", headers=people["head"]).json()["data"]
    assert points and all("citizen_id" not in p for p in points)
    assert client.get("/api/analytics/equity", headers=people["citizen"]).status_code == 403
    assert "wards" in client.get("/api/analytics/equity", headers=people["admin"]).json()["data"]


def test_reporting_signal():
    rest = [100] * 9
    assert equity_service.reporting_signal([20] * 8 + [4], rest)["signal"] == "reporting_drop"
    assert equity_service.reporting_signal([20] * 9, rest)["signal"] == "normal"
    # everyone reports less (a holiday week): not a ward problem
    assert equity_service.reporting_signal([20] * 8 + [8], [100] * 8 + [40])["signal"] == "normal"
    assert equity_service.reporting_signal([1] * 8 + [0], rest)["signal"] == "insufficient_data"


def test_researched_alert_rule_is_the_one_the_app_uses():
    pytest.importorskip("matplotlib")
    from ml import bengaluru
    rng = np.random.default_rng(0)
    X = np.concatenate([rng.poisson([2, 8, 30, 90], (12, 4)), rng.negative_binomial(3, 0.1, (12, 4))], axis=1).astype(float)
    X[10:, 2:4] = rng.binomial(X[10:, 2:4].astype(int), 0.3)   # only some wards: a shared drop is adjusted away
    flagged, enough = bengaluru.app_flags(X, X[8:])
    for t in range(8, len(X)):
        for d in range(X.shape[1]):
            own = X[t - 8:t + 1, d]
            s = equity_service.reporting_signal(list(own), list(X[t - 8:t + 1].sum(1) - own))["signal"]
            assert (s != "insufficient_data") == enough[t - 8, d] and (s == "reporting_drop") == flagged[t - 8, d]
    assert flagged.any() and not flagged.all()


def test_sustained_alert_matches_the_tested_research_design():
    pytest.importorskip("matplotlib")
    from ml import small_wards
    rng = np.random.default_rng(4)
    X = rng.negative_binomial(6, 6 / (6 + np.array([1, 4, 9, 20, 45, 80])), (70, 6))
    X[67:, 3:5] //= 4
    city = small_wards.City(X)
    for n in (48, 55, 62, 70):                       # shortest allowed history up to more than the method can use
        part = small_wards.City(X[:n]) if n < 62 else city
        want = -part.statistic("cusum 50, L=26", np.array([n - 1]), part.X)[0]
        got = equity_service.sustained_signals(X[max(0, n - 62):n])
        assert [g["evidence"] for g in got] == pytest.approx(want.round(2), abs=0.011)
    assert [g["signal"] for g in got][3:5] == ["reporting_drop"] * 2
    assert got[0]["signal"] == "insufficient_data"   # one report a week: even silence proves nothing
    assert equity_service.EVIDENCE_CUTOFF == pytest.approx(2.945283, abs=1e-6)


def test_ward_equity_switches_method_when_history_is_long_enough(people):
    now = datetime(2035, 1, 1)
    db = SessionLocal()
    try:
        wards = db.query(Ward).order_by(Ward.ward_number).limit(5).all()
        made = [Ward(ward_number=9000 + i, name=f"Test {i}", center_latitude=0, center_longitude=0) for i in range(5 - len(wards))]
        db.add_all(made); db.flush(); wards += made
        before = equity_service.ward_equity(db, now=datetime(2034, 2, 20), department_id=-1)
        assert before["method"] == "weekly" and before["weeksAvailable"] == 0
        for week in range(50):
            for i, w in enumerate(wards):
                for k in range(0 if (i == 0 and week < 4) else 8):
                    db.add(Complaint(citizen_id=people["citizen_id"], title="t", description="d", category="Garbage", ward_id=w.id, created_at=now - timedelta(days=7 * week + 1, hours=k)))
        db.flush()
        out = equity_service.ward_equity(db, now=now)
        by = {w["wardId"]: w for w in out["wards"]}
        assert out["method"] == "sustained"
        assert by[wards[0].id]["signal"] == "reporting_drop" and by[wards[1].id]["signal"] == "normal"
        assert len(by[wards[0].id]["weekly"]) == 9 and by[wards[0].id]["lastWeek"] == 0
    finally:
        db.rollback(); db.close()


def test_shapley_values_are_exact():
    f = lambda Z: 2 * Z[:, 0] + Z[:, 1] * Z[:, 2]
    phi, base = sla_risk_service.shapley(f, np.array([1.0, 2.0, 3.0]), np.zeros((4, 3)))
    assert base == pytest.approx(0) and phi == pytest.approx([2, 3, 3])


def test_deleting_a_complaint_removes_its_photo_unless_shared(client, people):
    from app.services.storage_service import delete_file, uploads_path
    url = _upload(client, people["citizen"], _png(91)).json()["data"]["url"]
    file = uploads_path() / url.rsplit("/", 1)[-1]
    first, second = (client.post("/api/complaints", json={**BODY, "image_url": url}, headers=people["citizen"]).json()["data"]["id"] for _ in range(2))
    client.delete(f"/api/complaints/{first}", headers=people["citizen"])
    assert file.exists()  # the other complaint still shows it
    client.delete(f"/api/complaints/{second}", headers=people["citizen"])
    assert not file.exists()
    outside = uploads_path().parent / "keep.png"
    for bad in ("/uploads/../keep.png", "/uploads/keep.png", "https://example.com/" + "a" * 32 + ".png", None):
        delete_file(bad)
    assert not outside.exists()
