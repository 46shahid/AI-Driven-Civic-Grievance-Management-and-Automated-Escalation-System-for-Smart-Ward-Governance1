"""Emails to residents about their own complaints.

Only to an address its owner confirmed, and only while they want them. A request adds a row to a queue and a background job sends
it, so a slow or broken mail server never delays or breaks the work itself. If the server stops in the middle of sending one email,
that email may arrive twice.
"""
from __future__ import annotations

import logging
import smtplib
from datetime import timedelta

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.security import create_link_token, link_is_for, link_token_user
from app.models.complaint import Complaint
from app.models.queued_email import QueuedEmail
from app.models.user import User, UserRole
from app.services import email_service, login_guard

logger = logging.getLogger("civicai")
settings = get_settings()

CONFIRM, STOP = "confirm-email", "stop-emails"
CONFIRM_HOURS = 72
BATCH = 50
GIVE_UP_AFTER = timedelta(days=2)  # older news is not worth sending
KEEP = timedelta(days=30)

EVENTS = {  # event: (subject after "Complaint #12", text)
    "received": ("was received", "We received your complaint. It is waiting for an officer."),
    "assigned": ("has an officer", "Your complaint was given to an officer, who now has a deadline to respond."),
    "delayed": ("is delayed", "Your complaint missed a deadline, so it was sent to the head of the department."),
    "resolved": ("is marked as fixed", "The officer says the problem is fixed. Please check the place. Then open the complaint to close it, or to send it back if the problem is still there."),
    "reopened": ("was sent back to the officer", "Your complaint is open again, and the officer has a new deadline."),
    "rejected": ("was not accepted", "Your complaint was not accepted. Open it to see its history."),
}


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _page(path: str, token: str = "") -> str:
    # The secret goes after '#', so browsers do not send it to servers or in Referer headers.
    return f"{settings.APP_URL.rstrip('/')}/{path}" + (f"#{token}" if token else "")


def wanted_by(user: User | None) -> bool:
    return bool(user and user.is_active and user.role == UserRole.CITIZEN and user.email_confirmed and user.email_updates)


# ---------------------------------------------------------------- the queue
def queue(db: Session, complaint: Complaint, event: str) -> None:
    """Call after the change itself is saved."""
    assert event in EVENTS
    if not email_service.enabled() or not wanted_by(db.get(User, complaint.citizen_id)):
        return
    if event == "delayed":  # every further missed deadline escalates again: one email is enough until something else happens
        last = db.query(QueuedEmail.event).filter(QueuedEmail.complaint_id == complaint.id).order_by(QueuedEmail.id.desc()).first()
        if last and last[0] == event:
            return
    db.add(QueuedEmail(user_id=complaint.citizen_id, complaint_id=complaint.id, event=event))
    db.commit()


def _claim(db: Session, row_id: int, attempts: int) -> QueuedEmail | None:
    """Take the row before sending, by setting its next try. Only one worker can, and a crash leads to another try later."""
    wait = timedelta(minutes=min(2 ** attempts, 240))
    taken = db.execute(update(QueuedEmail).where(QueuedEmail.id == row_id, QueuedEmail.state == "waiting", QueuedEmail.attempts == attempts)
                       .values(attempts=attempts + 1, next_try_at=utcnow() + wait))
    db.commit()
    return db.get(QueuedEmail, row_id) if taken.rowcount == 1 else None


def _outdated(db: Session, row: QueuedEmail) -> bool:
    newer = db.query(QueuedEmail.id).filter(QueuedEmail.complaint_id == row.complaint_id, QueuedEmail.id > row.id).first()
    return newer is not None or not wanted_by(db.get(User, row.user_id, populate_existing=True))


def _deliver(db: Session, row: QueuedEmail) -> None:
    user, complaint = db.get(User, row.user_id), db.get(Complaint, row.complaint_id)
    subject, text = EVENTS[row.event]
    stop = _page(STOP, create_link_token(STOP, user.id, user.email))
    email_service.send(user.email, f"Complaint #{complaint.id} {subject}", f"""Hello {_one_line(user.name)},

{text}

Complaint #{complaint.id}: {_one_line(complaint.title)}
{_page(f"complaints/{complaint.id}")}

You get this email because you reported this complaint in CivicAI.
To stop these emails: {stop}
""", stop)


def _try(db: Session, row: QueuedEmail) -> tuple[str, bool]:
    """Send one email. Returns its new state, and whether the mail server works well enough to go on."""
    try:
        _deliver(db, row)
        return "sent", True
    except smtplib.SMTPRecipientsRefused as exc:
        problem, go_on = exc, True
        state = "failed" if all(code >= 500 for code, _ in exc.recipients.values()) else "waiting"  # 5xx: there is no such address
    except (smtplib.SMTPDataError, ValueError) as exc:
        problem, go_on, state = exc, True, "waiting"
    except OSError as exc:  # cannot connect, sign in or encrypt: the others would fail too (SMTPException is an OSError)
        problem, go_on, state = exc, False, "waiting"
    logger.warning("An email update could not be sent (%s). %s", type(problem).__name__, "Giving up on it." if state == "failed" else "It will be tried again.")
    return state, go_on


def send_waiting(db: Session) -> int:
    """Send what is due. Returns how many emails were sent."""
    if not email_service.enabled():
        return 0
    now, sent = utcnow(), 0
    db.execute(delete(QueuedEmail).where(QueuedEmail.state != "waiting", QueuedEmail.created_at < now - KEEP))
    db.execute(update(QueuedEmail).where(QueuedEmail.state == "waiting", QueuedEmail.created_at < now - GIVE_UP_AFTER).values(state="failed"))
    db.commit()
    due = (db.query(QueuedEmail.id, QueuedEmail.attempts).filter(QueuedEmail.state == "waiting", QueuedEmail.next_try_at <= now)
           .order_by(QueuedEmail.id).limit(BATCH).all())
    for row_id, attempts in due:
        row = _claim(db, row_id, attempts)
        if row is None:
            continue  # another worker has it, or the complaint was withdrawn
        state, go_on = ("skipped", True) if _outdated(db, row) else _try(db, row)
        db.execute(update(QueuedEmail).where(QueuedEmail.id == row_id).values(state=state))
        db.commit()
        sent += state == "sent"
        if not go_on:
            break
    return sent


# ---------------------------------------------------------------- confirming an address, and stopping
def send_confirmation(db: Session, user: User) -> None:
    """Raises OSError if the mail server does not take it. The name is left out: anyone can register with someone else's address."""
    link = _page(CONFIRM, create_link_token(CONFIRM, user.id, user.email, CONFIRM_HOURS))
    email_service.send(user.email, "Confirm your email address for CivicAI", f"""Hello,

Someone registered in CivicAI with this address. If it was you, open this link within {CONFIRM_HOURS // 24} days to get updates about your complaints by email:

{link}

If it was not you, ignore this email. You will not get updates.
""")


def confirm_new_account(user_id: int) -> None:
    """Background job after registration. The person can ask for the email again in their profile."""
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if user and login_guard.email_allowed(db, CONFIRM, user.email):
            send_confirmation(db, user)
    except Exception as exc:  # no address or link in the log
        logger.error("A confirmation email could not be sent: %s", type(exc).__name__)
    finally:
        db.close()


def _user_of(db: Session, purpose: str, token: str) -> User | None:
    found = link_token_user(purpose, token)
    user = db.get(User, found[0]) if found else None
    return user if user and user.is_active and link_is_for(user.email, found[1]) else None


def confirm(db: Session, token: str) -> bool:
    user = _user_of(db, CONFIRM, token)
    if user is None:
        return False
    user.email_confirmed_at = user.email_confirmed_at or utcnow()
    db.commit()
    return True


def stop(db: Session, token: str) -> bool:
    user = _user_of(db, STOP, token)
    if user is None:
        return False
    user.email_updates = False
    db.commit()
    return True
