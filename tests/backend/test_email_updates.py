"""Emails to residents: who gets them, when, and what happens when sending fails."""
import smtplib
from datetime import timedelta
from email import message_from_bytes
from email.policy import default

import jwt
import pytest

from app.core import security
from app.core.clock import utcnow
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.models import AuthAttempt, Complaint, ComplaintAssignment, Department, Notification, QueuedEmail, User, UserRole
from app.services import email_service, email_updates
from app.services.assignment_service import DEFAULT_DEPARTMENT
from app.workers.scheduler import check_acknowledgement_deadlines

BODY = {"title": "Lamp\nout on Mill Lane", "description": "The street light has been dark for a week", "category": "Mail test", "severity": "LOW",
        "safety_risk": False, "location": {"latitude": 12.01, "longitude": 77.01}}


def _run(action):
    db = SessionLocal()
    try:
        result = action(db); db.commit()
        return result
    finally:
        db.close()


@pytest.fixture(scope="module")
def staff():
    def make(db):
        dept = db.query(Department).filter_by(name=DEFAULT_DEPARTMENT).first() or Department(name=DEFAULT_DEPARTMENT)
        db.add(dept); db.flush()
        u = User(name="Officer", email="mail_officer@test.com", password_hash=hash_password("Password1"), role=UserRole.OFFICER, department_id=dept.id, is_active=True)
        db.add(u); db.flush()
        return u.id
    uid = _run(make)
    yield {"id": uid, "headers": {"Authorization": f"Bearer {create_access_token(str(uid), 'OFFICER')}"}}
    _run(lambda db: db.query(User).filter_by(id=uid).update({"is_active": False, "department_id": None}))


@pytest.fixture()
def outbox(monkeypatch):
    """A mail server that keeps what it gets, or fails with `outbox.error`."""
    class Outbox(list):
        error = None
    box = Outbox()

    def send(to, subject, body, stop_link=None):
        if box.error:
            raise box.error
        box.append({"to": to, "subject": subject, "body": body, "stop": stop_link})
    monkeypatch.setattr(email_service, "send", send)
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "mail.test"); monkeypatch.setattr(email_service.settings, "SMTP_FROM", "no-reply@secure-test.com")
    _run(lambda db: (db.query(QueuedEmail).delete(), db.query(AuthAttempt).delete()))
    return box


@pytest.fixture()
def resident(client, outbox, request):
    """Registered, address confirmed through the link in the email."""
    email = f"mail{abs(hash(request.node.name))}@secure-test.com"
    data = client.post("/api/auth/register", json={"name": "Asha\tRao", "email": email, "password": "Password1"}).json()["data"]
    assert data["user"]["email_confirmed"] is False
    [mail] = outbox
    assert client.post("/api/auth/confirm-email", json={"token": _token(mail["body"])}).status_code == 200
    outbox.clear()
    return {"id": data["user"]["id"], "email": email, "headers": {"Authorization": f"Bearer {data['access_token']}"}}


def _token(body):
    return next(line for line in body.splitlines() if "#" in line and "http" in line).split("#")[1]


def _report(client, who, officer=None):
    cid = client.post("/api/complaints", json=BODY, headers=who["headers"]).json()["data"]["id"]
    if officer:  # other test modules have officers too: pin it
        def pin(db):
            db.query(ComplaintAssignment).filter_by(complaint_id=cid).delete()
            db.add(ComplaintAssignment(complaint_id=cid, assigned_to=officer["id"], acknowledgement_deadline=utcnow() + timedelta(hours=6)))
        _run(pin)
    return cid


def _send():
    return _run(email_updates.send_waiting)


def _make_due():
    _run(lambda db: db.query(QueuedEmail).update({"next_try_at": utcnow() - timedelta(seconds=1)}))


def _states():
    return _run(lambda db: [s for (s,) in db.query(QueuedEmail.state).order_by(QueuedEmail.id)])


# ---------------------------------------------------------------- what is sent
def test_a_complaint_from_report_to_reopening(client, staff, resident, outbox):
    cid = _report(client, resident, staff)
    assert _send() == 1
    mail = outbox[0]
    assert mail["to"] == resident["email"] and mail["subject"] == f"Complaint #{cid} has an officer"
    assert "Hello Asha Rao," in mail["body"] and "Lamp out on Mill Lane" in mail["body"] and mail["body"].count(f"/complaints/{cid}\n") == 1
    assert BODY["description"] not in mail["body"] and "12.01" not in mail["body"]     # no more than needed
    assert mail["stop"] in mail["body"]
    client.post(f"/api/complaints/{cid}/acknowledge", json={}, headers=staff["headers"])
    assert _send() == 0                                                                 # small steps stay in the app
    assert client.post(f"/api/complaints/{cid}/resolve", json={"description": "New lamp"}, headers=staff["headers"]).status_code == 200
    assert _send() == 1
    assert client.post(f"/api/complaints/{cid}/reopen", json={"reason": "Still dark"}, headers=resident["headers"]).status_code == 200
    assert _send() == 1
    assert client.post(f"/api/complaints/{cid}/status", json={"status": "REJECTED"}, headers=staff["headers"]).status_code == 200
    assert _send() == 1
    assert [m["subject"].split(" ", 2)[2] for m in outbox[1:]] == ["is marked as fixed", "was sent back to the officer", "was not accepted"]
    assert _send() == 0


def test_only_the_latest_news_is_sent(client, staff, resident, outbox):
    cid = _report(client, resident, staff)
    client.post(f"/api/complaints/{cid}/resolve", json={"description": "New lamp"}, headers=staff["headers"])
    assert _send() == 1 and "marked as fixed" in outbox[0]["subject"]
    assert _states() == ["skipped", "sent"]


def test_repeated_delays_send_one_email(client, staff, resident, outbox):
    cid = _report(client, resident, staff); _send(); outbox.clear()
    _run(lambda db: db.query(ComplaintAssignment).filter_by(complaint_id=cid).update({"acknowledgement_deadline": utcnow() - timedelta(hours=1)}))
    _run(check_acknowledgement_deadlines)
    assert _run(lambda db: db.query(Notification).filter_by(complaint_id=cid, user_id=resident["id"], type="ESCALATION").count()) == 1
    assert _send() == 1 and "is delayed" in outbox[0]["subject"]
    _run(lambda db: email_updates.queue(db, db.get(Complaint, cid), "delayed"))
    assert _send() == 0


def test_long_links_and_other_alphabets_survive(monkeypatch):
    raw = []
    class Server:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def starttls(self, context): pass
        def send_message(self, message): raw.append(message.as_bytes())
    monkeypatch.setattr(smtplib, "SMTP", Server)
    for name, value in {"SMTP_HOST": "mail.test", "SMTP_FROM": "CivicAI <no-reply@secure-test.com>", "SMTP_USER": "", "SMTP_PORT": 587}.items():
        monkeypatch.setattr(email_service.settings, name, value)
    link = "https://city.example/stop-emails#" + "a1B2-_." * 40
    email_service.send("a@secure-test.com", "Complaint #1", f"सड़क पर गड्ढा\n{link}\n", link)
    assert f"List-Unsubscribe: <{link}>\r\n".encode() in raw[0]
    message = message_from_bytes(raw[0], policy=default)
    assert message.get_content().splitlines() == ["सड़क पर गड्ढा", link]
    assert message["Message-ID"].endswith("@secure-test.com>") and message["Date"]


# ---------------------------------------------------------------- who gets it
def test_nothing_goes_to_an_unconfirmed_address(client, staff, outbox):
    data = client.post("/api/auth/register", json={"name": "http://spam.example", "email": "stranger@secure-test.com", "password": "Password1"}).json()["data"]
    assert len(outbox) == 1 and "spam.example" not in outbox[0]["body"]    # strangers cannot be sent chosen text
    _report(client, {"headers": {"Authorization": f"Bearer {data['access_token']}"}}, staff)
    assert _send() == 0 and _states() == []


def test_turning_updates_off_and_on(client, staff, resident, outbox):
    _report(client, resident, staff)
    r = client.put("/api/auth/email-updates", json={"enabled": False}, headers=resident["headers"]).json()["data"]
    assert r["email_updates"] is False
    assert _send() == 0 and _states() == ["skipped"]        # also what was already waiting
    client.put("/api/auth/email-updates", json={"enabled": True}, headers=resident["headers"])
    _report(client, resident, staff)
    assert _send() == 1


def test_stop_link_works_without_signing_in(client, staff, resident, outbox):
    _report(client, resident, staff); _send()
    token = outbox[0]["stop"].split("#")[1]
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 400     # only for its own purpose
    assert client.post("/api/auth/stop-emails", json={"token": token}).status_code == 200
    assert client.get("/api/auth/me", headers=resident["headers"]).json()["data"]["email_updates"] is False
    _report(client, resident, staff)
    assert _send() == 0


def test_links_cannot_be_forged_or_used_to_sign_in(client, resident):
    good = security.create_link_token("stop-emails", resident["id"], resident["email"])
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {good}"}).status_code == 401
    claims = jwt.decode(good, options={"verify_signature": False})
    for bad in (jwt.encode(claims, security.settings.JWT_SECRET, algorithm="HS256"), good[:-3] + "abc", "x" * 30,
                security.create_link_token("stop-emails", resident["id"], "someone-else@secure-test.com"),
                resident["headers"]["Authorization"][7:]):
        assert client.post("/api/auth/stop-emails", json={"token": bad}).status_code == 400
    expired = security.create_link_token("confirm-email", resident["id"], resident["email"], hours=-1)
    assert client.post("/api/auth/confirm-email", json={"token": expired}).status_code == 400


def test_asking_for_the_confirmation_again(client, outbox):
    data = client.post("/api/auth/register", json={"name": "Again", "email": "again@secure-test.com", "password": "Password1"}).json()["data"]
    h = {"Authorization": f"Bearer {data['access_token']}"}; ask = lambda: client.post("/api/auth/send-confirmation", headers=h).status_code
    outbox.error = ConnectionRefusedError()
    assert ask() == 502                                     # says so
    outbox.error = None
    assert [ask(), ask()] == [200, 429]                     # 3 an hour, counting the one at registration
    client.post("/api/auth/confirm-email", json={"token": _token(outbox[-1]["body"])})
    assert ask() == 400


def test_an_emailed_reset_link_confirms_the_address_and_an_administrators_does_not(client, outbox):
    from app.services.password_service import create_link
    for i, by_admin in enumerate((False, True)):
        email = f"proof{i}@secure-test.com"
        uid = client.post("/api/auth/register", json={"name": "Proof", "email": email, "password": "Password1"}).json()["data"]["user"]["id"]
        link = _run(lambda db: create_link(db, db.get(User, uid), 30, created_by=uid if by_admin else None))
        assert client.post("/api/auth/reset-password", json={"token": link.split("#")[1], "password": "Password2"}).status_code == 200
        assert _run(lambda db: db.get(User, uid).email_confirmed) is not by_admin


# ---------------------------------------------------------------- when sending fails
def test_a_broken_mail_server_does_not_break_the_work(client, staff, resident, outbox):
    outbox.error = smtplib.SMTPServerDisconnected()
    first, _ = _report(client, resident, staff), _report(client, resident, staff)
    assert client.post(f"/api/complaints/{first}/resolve", json={"description": "New lamp"}, headers=staff["headers"]).status_code == 200
    assert _send() == 0
    assert "sent" not in _states()
    outbox.error = None
    _make_due()
    assert _send() == 2                                     # arrives once the server is back
    assert _send() == 0


def test_it_waits_longer_after_each_failure_and_gives_up_after_two_days(client, staff, resident, outbox):
    outbox.error = TimeoutError()
    _report(client, resident, staff)
    waits = []
    for _ in range(4):
        _make_due(); _send()
        waits.append(_run(lambda db: round((db.query(QueuedEmail).one().next_try_at - utcnow()).total_seconds() / 60)))
    assert waits == [1, 2, 4, 8]
    _run(lambda db: db.query(QueuedEmail).update({"created_at": utcnow() - timedelta(days=3)}))
    outbox.error = None
    assert _send() == 0 and _states() == ["failed"]


@pytest.mark.parametrize("code, state", [(550, "failed"), (451, "waiting")])
def test_refused_address(client, staff, resident, outbox, code, state):
    outbox.error = smtplib.SMTPRecipientsRefused({resident["email"]: (code, b"no")})
    _report(client, resident, staff); _send()
    assert _states() == [state]


def test_two_workers_send_one_email(client, staff, resident, outbox, monkeypatch):
    _report(client, resident, staff)
    real, other = email_updates._claim, SessionLocal()
    def both(db, row_id, attempts):                          # another worker takes it in between
        assert real(other, row_id, attempts) is not None
        return real(db, row_id, attempts)
    monkeypatch.setattr(email_updates, "_claim", both)
    assert _send() == 0 and outbox == []
    other.close()


def test_withdrawing_a_complaint_removes_its_emails(client, staff, resident, outbox):
    cid = _report(client, resident, staff)
    assert client.delete(f"/api/complaints/{cid}", headers=resident["headers"]).status_code == 200
    assert _send() == 0 and _states() == []


def test_without_email_nothing_is_queued(client, staff, resident, outbox, monkeypatch):
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "")
    _report(client, resident, staff)
    assert _states() == [] and _send() == 0
    assert client.get("/api/auth/options").json()["data"]["emailUpdates"] is False
    assert client.post("/api/auth/send-confirmation", headers=resident["headers"]).status_code == 400
