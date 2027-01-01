"""The complaint list: pages, search, order, counts, and who sees what."""
from datetime import timedelta

import pytest

from app.core.clock import utcnow
from app.core.database import SessionLocal
from app.core.deps import can_view_complaint
from app.core.security import create_access_token, hash_password
from app.models import Complaint, ComplaintAssignment, ComplaintStatus, Department, Priority, User, UserRole
from app.services.complaint_list import visible_complaints

S, P = ComplaintStatus, Priority
ROWS = [  # title, description, category, status, priority, score, breach risk
    ("Zebra crossing faded", "Paint worn off near the school", "Roads", S.ASSIGNED, P.HIGH, 70, 0.2),
    ("Lamp 100% dark", "Whole lane_7 is unlit", "Streetlight", S.ESCALATED, P.LOW, 20, 0.9),
    ("Overflowing bin", "Rubbish by the school gate", "Garbage", S.RESOLVED, P.CRITICAL, 90, None),
    ("Burst pipe", "Water on the road", "Water", S.AI_ANALYZED, P.CRITICAL, 95, 0.5),
    ("Loose manhole", "Cover rattles", "Drainage", S.REJECTED, None, None, None),
]


@pytest.fixture(scope="module")
def world():
    db = SessionLocal()
    made, out = [], {}
    try:
        dept = Department(name="List test"); db.add(dept); db.flush()
        for key, role, d in (("citizen", UserRole.CITIZEN, None), ("crowd", UserRole.CITIZEN, None), ("officer", UserRole.OFFICER, dept.id), ("head", UserRole.DEPARTMENT_HEAD, dept.id),
                             ("no_dept_head", UserRole.DEPARTMENT_HEAD, None), ("admin", UserRole.ADMIN, None)):
            u = User(name=key, email=f"list_{key}@test.com", password_hash=hash_password("Password1"), role=role, department_id=d, is_active=True)
            db.add(u); db.flush()
            out[key], out[key + "_id"] = {"Authorization": f"Bearer {create_access_token(str(u.id), role.value)}"}, u.id
        now = utcnow()
        for i, (title, text, category, status, priority, score, risk) in enumerate(ROWS):
            made.append(Complaint(citizen_id=out["citizen_id"], title=title, description=text, category=category, status=status, priority=priority, priority_score=score,
                                  breach_risk=risk, department_id=dept.id if i < 3 else None, created_at=now - timedelta(hours=i)))
        for i in range(60):  # all at the same moment, so the order has ties
            made.append(Complaint(citizen_id=out["crowd_id"], title=f"Crowd {i}", description="Many at once", category="Roads", status=S.ASSIGNED, priority=P.LOW, priority_score=10, created_at=now))
        db.add_all(made); db.flush()
        for _ in range(2):  # reassigned back to the same officer: still one complaint
            db.add(ComplaintAssignment(complaint_id=made[0].id, assigned_to=out["officer_id"], acknowledgement_deadline=now))
        db.commit()
        out["ids"] = [c.id for c in made[:len(ROWS)]]
        yield out
    finally:
        db.rollback()
        ids = [c.id for c in made]
        db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id.in_(ids)).delete()
        db.query(Complaint).filter(Complaint.id.in_(ids)).delete()
        db.query(User).filter(User.email.like("list!_%", escape="!")).update({"is_active": False, "department_id": None}, synchronize_session=False)
        db.commit(); db.close()


@pytest.fixture()
def ask(client, world):
    def ask(who="citizen", **params):
        r = client.get("/api/complaints", params=params, headers=world[who])
        assert r.status_code == 200, r.text
        return r.json()["data"]
    return ask


def titles(page):
    return [c["title"].split()[0] for c in page["items"]]


@pytest.mark.parametrize("sort", ["newest", "priority", "risk", "next"])
def test_pages_hold_every_complaint_once(ask, sort):
    pages = [ask("crowd", sort=sort, skip=skip, limit=25) for skip in (0, 25, 50, 75)]
    assert [len(p["items"]) for p in pages] == [25, 25, 10, 0]
    assert {p["total"] for p in pages} == {60}
    assert len({c["id"] for p in pages for c in p["items"]}) == 60


def test_views_and_counts(ask):
    assert ask()["counts"] == {"all": 5, "open": 3, "waiting": 1, "escalated": 1, "critical": 2, "resolved": 1}
    for view, expected in {"open": ["Zebra", "Lamp", "Burst"], "waiting": ["Burst"], "escalated": ["Lamp"], "critical": ["Overflowing", "Burst"], "resolved": ["Overflowing"]}.items():
        page = ask(view=view)
        assert titles(page) == expected
        assert page["total"] == len(expected)


def test_order(ask):
    assert titles(ask(sort="newest")) == ["Zebra", "Lamp", "Overflowing", "Burst", "Loose"]
    assert titles(ask(sort="priority")) == ["Burst", "Overflowing", "Zebra", "Lamp", "Loose"]
    assert titles(ask(sort="risk"))[:3] == ["Lamp", "Burst", "Zebra"]
    assert titles(ask(sort="next", view="open")) == ["Lamp", "Burst", "Zebra"]


@pytest.mark.parametrize("q, expected", [
    ("school", ["Zebra", "Overflowing"]), ("SCHOOL garbage", ["Overflowing"]), ("school water", []), ("  ", ["Zebra", "Lamp", "Overflowing", "Burst", "Loose"]),
    ("100%", ["Lamp"]), ("%", ["Lamp"]), ("_", ["Lamp"]), ("\\", []), ("'; drop table complaints; --", []), ("a\0b", []), ("#999999999", []), ("99999999999999999999", []),
])
def test_search(ask, q, expected):
    page = ask(q=q)
    assert titles(page) == expected
    assert page["counts"]["all"] == len(expected)   # the counts follow the search


def test_search_by_number(ask, world):
    first, second = world["ids"][:2]
    assert [c["id"] for c in ask(q=f"#{second}")["items"]] == [second]
    assert first in [c["id"] for c in ask(q=str(first))["items"]]


def test_search_does_not_reach_other_peoples_complaints(ask, world):
    assert ask("crowd", q="Zebra")["total"] == 0
    assert ask("crowd", q=f"#{world['ids'][0]}")["counts"]["all"] == 0
    assert titles(ask("officer")) == ["Zebra"]
    assert titles(ask("head")) == ["Zebra", "Lamp", "Overflowing"]
    assert ask("admin", q="Zebra")["total"] == 1


def test_head_without_a_department_sees_nothing(ask):
    assert ask("no_dept_head")["counts"]["all"] == 0


def test_list_and_single_complaint_follow_the_same_rules(world):
    db = SessionLocal()
    try:
        everything = db.query(Complaint).all()
        for who in ("citizen", "crowd", "officer", "head", "no_dept_head", "admin"):
            user = db.get(User, world[who + "_id"])
            assert {c.id for c in visible_complaints(db, user)} == {c.id for c in everything if can_view_complaint(c, user)}, who
    finally:
        db.close()


@pytest.mark.parametrize("bad", [{"limit": 0}, {"limit": 101}, {"skip": -1}, {"view": "everything"}, {"sort": "title"}, {"q": "x" * 101}])
def test_bad_values_are_refused(client, world, bad):
    assert client.get("/api/complaints", params=bad, headers=world["admin"]).status_code == 422
