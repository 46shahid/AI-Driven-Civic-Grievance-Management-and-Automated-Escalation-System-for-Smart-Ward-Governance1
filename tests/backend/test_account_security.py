"""Sessions, sign-in limits, password changes and resets, the signing secret, and database migrations."""
import smtplib
from datetime import datetime, timedelta

import jwt
import pytest
from sqlalchemy import create_engine, inspect, text

from app.core import config
from app.core.config import Settings, get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.migrate import upgrade_database
from app.models import AuditLog, AuthAttempt, PasswordReset, User, UserRole
from app.services import email_service, login_guard

settings = get_settings()
OLD, NEW = "Password1", "another-Password2"


@pytest.fixture(autouse=True)
def no_earlier_attempts():
    db = SessionLocal(); db.query(AuthAttempt).delete(); db.commit(); db.close()


def _account(client, name, role=None):
    email = f"{name}@secure-test.com"
    client.post("/api/auth/register", json={"name": name, "email": email, "password": OLD})
    if role:
        db = SessionLocal(); db.query(User).filter_by(email=email).update({"role": role}); db.commit(); db.close()
    return email


def _login(client, email, password=OLD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def _auth(response):
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _claims(headers):
    return jwt.decode(headers["Authorization"][7:], settings.JWT_SECRET, algorithms=["HS256"])


def _works(client, headers):
    return client.get("/api/auth/me", headers=headers).status_code == 200


# ---------------------------------------------------------------- signing secret
def test_public_or_short_secrets_are_never_used(caplog):
    good = "k" * 40
    make = lambda secret, sqlite: config.signing_secret(Settings(JWT_SECRET=secret, USE_SQLITE=sqlite, _env_file=None))
    assert make(good, False) == make(good, True) == good
    for bad in ("", "change_this_super_secret_key_in_production", "short"):
        with pytest.raises(SystemExit):
            make(bad, False)                       # a real deployment refuses to start
        a, b = make(bad, True), make(bad, True)    # a local trial gets a random one
        assert len(a) == 64 and a != b and bad not in caplog.text.replace("JWT_SECRET", "") or bad == ""


# ---------------------------------------------------------------- sessions
def test_session_is_short_renewable_and_capped(client):
    head = _auth(_login(client, _account(client, "session")))
    first = _claims(head)
    assert first["exp"] - first["auth"] == pytest.approx(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, abs=2)
    renewed = client.post("/api/auth/refresh", headers=head)
    assert renewed.status_code == 200 and _claims(_auth(renewed))["auth"] == first["auth"]   # the cap does not move
    from app.core.security import create_access_token
    started = int(datetime.now().timestamp()) - settings.SESSION_MAX_HOURS * 3600
    almost = create_access_token(first["sub"], "CITIZEN", first["ver"], started + 60)
    assert jwt.decode(almost, settings.JWT_SECRET, algorithms=["HS256"])["exp"] == started + 60 + settings.SESSION_MAX_HOURS * 3600
    over = create_access_token(first["sub"], "CITIZEN", first["ver"], started - 1)
    assert client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {over}"}).status_code == 401


def test_forged_and_old_style_tokens_are_refused(client):
    good = _claims(_auth(_login(client, _account(client, "forge"))))
    send = lambda token: client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
    assert send(jwt.encode(good, settings.JWT_SECRET, algorithm="HS256")) == 200
    assert send(jwt.encode(good, "change_this_super_secret_key_in_production", algorithm="HS256")) == 401
    assert send(jwt.encode(good, None, algorithm="none")) == 401
    assert send(jwt.encode({k: v for k, v in good.items() if k != "ver"}, settings.JWT_SECRET, algorithm="HS256")) == 401


def test_sign_out_everywhere_and_disabling_end_all_sessions(client):
    email = _account(client, "everywhere"); admin = _auth(_login(client, _account(client, "boss1", UserRole.ADMIN)))
    phone, laptop = _auth(_login(client, email)), _auth(_login(client, email))
    assert client.post("/api/auth/sign-out-everywhere", headers=phone).status_code == 200
    assert not _works(client, phone) and not _works(client, laptop)
    head = _auth(_login(client, email)); user = _claims(head)["sub"]
    for active in (False, True):
        client.put(f"/api/admin/users/{user}", json={"is_active": active}, headers=admin)
    assert not _works(client, head)   # enabling the account again does not revive old sessions


# ---------------------------------------------------------------- limits
def test_wrong_passwords_are_limited_then_allowed_again(client):
    email, other = _account(client, "guess"), _account(client, "bystander")
    for _ in range(settings.LOGIN_MAX_FAILURES):
        assert _login(client, email, "wrong").status_code == 401
    blocked = _login(client, email)                       # even the right password has to wait
    assert blocked.status_code == 429 and 0 < int(blocked.headers["Retry-After"]) <= settings.LOGIN_WINDOW_MINUTES * 60
    assert "Try again in" in blocked.json()["message"]
    assert _login(client, email.upper().replace("SECURE-TEST.COM", "secure-test.com"), "x").status_code == 429   # changing case does not help
    assert _login(client, other).status_code == 200       # others are not affected
    db = SessionLocal(); rows = db.query(AuthAttempt).all()
    assert all(email not in r.key and len(r.key) == 64 for r in rows)
    for r in rows:
        r.created_at -= timedelta(minutes=settings.LOGIN_WINDOW_MINUTES, seconds=1)
    db.commit(); db.close()
    assert _login(client, email).status_code == 200


def test_success_clears_mistakes_and_unknown_accounts_look_the_same(client):
    email = _account(client, "typo")
    for _ in range(3):
        for _ in range(settings.LOGIN_MAX_FAILURES - 1):
            assert _login(client, email, "wrong").status_code == 401
        assert _login(client, email).status_code == 200
    known, unknown = _login(client, email, "wrong"), _login(client, "nobody@secure-test.com", "wrong")
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    for _ in range(settings.LOGIN_MAX_FAILURES - 1):
        _login(client, "nobody@secure-test.com", "wrong")
    assert _login(client, "nobody@secure-test.com", "wrong").status_code == 429


def test_many_addresses_and_many_emails_are_limited(client, monkeypatch):
    email = _account(client, "spread")
    db = SessionLocal()
    try:
        for i in range(settings.LOGIN_MAX_FAILURES * 5):
            login_guard.begin_login(db, email, f"10.0.0.{i}")
        with pytest.raises(Exception) as refused:
            login_guard.begin_login(db, email, "10.0.1.1")
        assert refused.value.status_code == 429
        monkeypatch.setattr(login_guard.settings, "LOGIN_MAX_FAILURES_PER_ADDRESS", 3)
        for i in range(3):
            login_guard.begin_login(db, f"p{i}@secure-test.com", "10.9.9.9")
        with pytest.raises(Exception):
            login_guard.begin_login(db, "p9@secure-test.com", "10.9.9.9")
        monkeypatch.setattr(login_guard.settings, "REQUESTS_PER_HOUR_PER_ADDRESS", 2)
        codes = [client.post("/api/auth/register", json={"name": "Many", "email": f"many{i}@secure-test.com", "password": OLD}).status_code for i in range(3)]
        assert codes == [200, 200, 429]
    finally:
        db.close()


# ---------------------------------------------------------------- passwords
def test_change_password(client):
    email = _account(client, "change"); here, elsewhere = _auth(_login(client, email)), _auth(_login(client, email))
    change = lambda current, new: client.post("/api/auth/change-password", json={"current_password": current, "new_password": new}, headers=here)
    assert change("wrong", NEW).status_code == 400
    assert change(OLD, "tiny5x").status_code == 422
    assert "tiny5x" not in change(OLD, "tiny5x").text                  # the reply does not repeat the password
    assert change(OLD, "é" * 40).status_code == 422                 # 80 bytes: bcrypt would cut it
    done = change(OLD, NEW)
    assert done.status_code == 200 and _works(client, _auth(done))
    assert not _works(client, here) and not _works(client, elsewhere)
    assert _login(client, email).status_code == 401 and _login(client, email, NEW).status_code == 200


def _token(link):
    assert link.startswith(f"{settings.APP_URL}/reset-password#")
    return link.split("#")[1]


def test_admin_link_works_once_and_ends_sessions(client):
    email = _account(client, "forgot"); head = _auth(_login(client, email)); user = _claims(head)["sub"]
    admin = _auth(_login(client, _account(client, "boss2", UserRole.ADMIN)))
    make = lambda who: client.post(f"/api/admin/users/{user}/reset-link", headers=who)
    assert make(head).status_code == 403
    replaced, token = (_token(make(admin).json()["data"]["link"]) for _ in range(2))
    use = lambda t, p=NEW: client.post("/api/auth/reset-password", json={"token": t, "password": p})
    for _ in range(settings.LOGIN_MAX_FAILURES + 1):
        _login(client, email, "wrong")
    assert use(replaced).status_code == 400 and use("x" * 43).status_code == 400
    assert use(token, "short").status_code == 422
    assert use(token).status_code == 200 and use(token).status_code == 400
    assert not _works(client, head)
    assert _login(client, email, NEW).status_code == 200             # the reset also lifts the block
    db = SessionLocal()
    assert not db.query(PasswordReset).filter(PasswordReset.token_hash == token).count()   # only a hash is stored
    assert {"PASSWORD_RESET_LINK", "PASSWORD_RESET"} <= {a.event_type for a in db.query(AuditLog).filter(AuditLog.complaint_id.is_(None))}
    assert not db.query(AuditLog).filter(AuditLog.description.contains(token)).count()
    db.close()


def test_expired_links_and_disabled_accounts_are_refused(client):
    email = _account(client, "late"); admin = _auth(_login(client, _account(client, "boss3", UserRole.ADMIN)))
    db = SessionLocal(); user = db.query(User).filter_by(email=email).one(); uid = user.id
    make = lambda: client.post(f"/api/admin/users/{uid}/reset-link", headers=admin)
    use = lambda link: client.post("/api/auth/reset-password", json={"token": _token(link), "password": NEW}).status_code
    link = make().json()["data"]["link"]
    db.query(PasswordReset).filter_by(user_id=uid).update({"expires_at": datetime.utcnow() - timedelta(seconds=1)}); db.commit()
    assert use(link) == 400
    link = make().json()["data"]["link"]; user.is_active = False; db.commit(); db.close()
    assert use(link) == 400 and make().status_code == 400


def test_reset_email(client, monkeypatch):
    email = _account(client, "mail"); ask = lambda e: client.post("/api/auth/forgot-password", json={"email": e})
    assert client.get("/api/auth/options").json()["data"] == {"resetByEmail": False, "emailUpdates": False}
    assert ask(email).status_code == 400                              # says so instead of pretending to send
    sent = []
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "mail.test"); monkeypatch.setattr(email_service.settings, "SMTP_FROM", "no-reply@secure-test.com")
    monkeypatch.setattr(email_service, "send", lambda to, subject, body: sent.append((to, body)))
    assert client.get("/api/auth/options").json()["data"] == {"resetByEmail": True, "emailUpdates": True}
    known, unknown = ask(email), ask("nobody@secure-test.com")
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert [to for to, _ in sent] == [email]
    token = next(line for line in sent[0][1].splitlines() if "#" in line).split("#")[1]
    assert client.post("/api/auth/reset-password", json={"token": token, "password": NEW}).status_code == 200
    for _ in range(5):
        assert ask(email).status_code == 200
    assert len(sent) == 3                                             # at most 3 an hour, without telling the caller


@pytest.mark.parametrize("encrypted", [True, False])
def test_email_is_never_sent_without_encryption(monkeypatch, encrypted):
    done = []

    class Server:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def login(self, *args): done.append("login")
        def send_message(self, message): done.append("send")
        def starttls(self, context):
            if not encrypted:
                raise smtplib.SMTPNotSupportedError("STARTTLS extension not supported by server.")
            done.append("encrypt")

    monkeypatch.setattr(smtplib, "SMTP", Server)
    for name, value in {"SMTP_HOST": "mail.test", "SMTP_FROM": "no-reply@secure-test.com", "SMTP_USER": "u", "SMTP_PORT": 587}.items():
        monkeypatch.setattr(email_service.settings, name, value)
    if encrypted:
        email_service.send("a@secure-test.com", "Subject", "Body")
        assert done == ["encrypt", "login", "send"]
    else:
        with pytest.raises(smtplib.SMTPException):
            email_service.send("a@secure-test.com", "Subject", "Body")
        assert done == []


# ---------------------------------------------------------------- migrations
def _differences(eng):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    with eng.connect() as c:
        return compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata)


def test_migrations_build_exactly_what_the_models_describe():
    assert _differences(engine) == []


def test_a_database_from_before_migrations_keeps_its_data(tmp_path):
    from alembic import command
    from app.core.migrate import config as alembic_config
    eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as c:
        cfg = alembic_config(); cfg.attributes["connection"] = c
        command.upgrade(cfg, "0001")
    with eng.begin() as c:   # as an early version left it
        c.execute(text("DROP TABLE alembic_version"))
        for table, column in (("complaints", "breach_risk"), ("complaints", "breach_risk_method"), ("resolutions", "evidence_hash"), ("resolutions", "evidence_check")):
            c.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
        c.execute(text("INSERT INTO users (id,name,email,password_hash,role,is_active,created_at,updated_at) VALUES (7,'A','a@old.test','x','CITIZEN',1,'2026-01-01','2026-01-01')"))
        c.execute(text("INSERT INTO complaints (id,citizen_id,title,description,category,severity,safety_risk,status,created_at,updated_at) VALUES (3,7,'T','D','Garbage','LOW',0,'SUBMITTED','2026-01-01','2026-01-01')"))
    upgrade_database(eng); upgrade_database(eng)   # a second start changes nothing
    with eng.connect() as c:
        assert c.execute(text("SELECT title, citizen_id, breach_risk FROM complaints")).all() == [("T", 7, None)]
        assert c.execute(text("SELECT email, token_version FROM users")).all() == [("a@old.test", 0)]
    assert "password_resets" in inspect(eng).get_table_names() and _differences(eng) == []
    eng.dispose()
