"""Emails about complaints that are waiting to be sent, or were handled recently."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.database import Base


class QueuedEmail(Base):
    """What happened, not the text: the email is written when it is sent, so no address or message is stored here."""
    __tablename__ = "queued_emails"
    __table_args__ = (Index("ix_queued_emails_state_next_try_at", "state", "next_try_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), index=True, nullable=False)
    event: Mapped[str] = mapped_column(String(30), nullable=False)
    state: Mapped[str] = mapped_column(String(10), default="waiting", nullable=False)  # waiting | sent | skipped | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    next_try_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
