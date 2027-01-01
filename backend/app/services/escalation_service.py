"""Shared escalation helpers."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.escalation import Escalation, EscalationStatus


def close_open_escalations(db: Session, complaint_id: int) -> int:
    """Mark every open or acknowledged escalation as resolved. The caller commits."""
    return (db.query(Escalation)
            .filter(Escalation.complaint_id == complaint_id, Escalation.status != EscalationStatus.RESOLVED)
            .update({"status": EscalationStatus.RESOLVED}, synchronize_session="fetch"))
