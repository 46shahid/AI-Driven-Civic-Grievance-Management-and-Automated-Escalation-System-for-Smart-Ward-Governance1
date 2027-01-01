"""The complaint list: who sees what, views, search and order. The database does the work, so it holds for any number of complaints."""
import enum
import re

from sqlalchemy import and_, case, false, func, or_, select, true
from sqlalchemy.orm import Query, Session

from app.models.complaint import Complaint, ComplaintStatus, Priority
from app.models.complaint_assignment import ComplaintAssignment
from app.models.user import User, UserRole


class ComplaintView(str, enum.Enum):
    ALL = "all"
    OPEN = "open"
    WAITING = "waiting"
    ESCALATED = "escalated"
    CRITICAL = "critical"
    RESOLVED = "resolved"


class ComplaintSort(str, enum.Enum):
    NEWEST = "newest"
    PRIORITY = "priority"
    RISK = "risk"
    NEXT = "next"  # escalated first, then by priority


FINISHED = (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED)
VIEWS = {
    ComplaintView.ALL: true(),
    ComplaintView.OPEN: Complaint.status.not_in(FINISHED),
    ComplaintView.WAITING: Complaint.status.in_((ComplaintStatus.SUBMITTED, ComplaintStatus.AI_ANALYZED)),
    ComplaintView.ESCALATED: Complaint.status == ComplaintStatus.ESCALATED,
    ComplaintView.CRITICAL: Complaint.priority == Priority.CRITICAL,
    ComplaintView.RESOLVED: Complaint.status.in_((ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED)),
}

_rank = case({Priority.CRITICAL: 3, Priority.HIGH: 2, Priority.MEDIUM: 1, Priority.LOW: 0}, value=Complaint.priority, else_=-1).desc()
_score = func.coalesce(Complaint.priority_score, -1).desc()
_newest = Complaint.id.desc()  # unique, so no complaint is repeated or skipped between pages
SORTS = {
    ComplaintSort.NEWEST: (Complaint.created_at.desc(), _newest),
    ComplaintSort.PRIORITY: (_rank, _score, _newest),
    ComplaintSort.RISK: (func.coalesce(Complaint.breach_risk, -1).desc(), _newest),
    ComplaintSort.NEXT: (case((VIEWS[ComplaintView.ESCALATED], 0), else_=1), _score, _newest),
}


def visible_complaints(db: Session, user: User) -> Query:
    """The same rules as can_view_complaint, as a query."""
    query = db.query(Complaint)
    if user.role == UserRole.ADMIN:
        return query
    if user.role == UserRole.CITIZEN:
        return query.filter(Complaint.citizen_id == user.id)
    if user.role == UserRole.OFFICER:
        return query.filter(Complaint.id.in_(select(ComplaintAssignment.complaint_id).where(ComplaintAssignment.assigned_to == user.id)))
    return query.filter(Complaint.department_id == user.department_id if user.department_id is not None else false())


def search(query: Query, text: str) -> Query:
    """Every word must appear in the title, description or category. "#12" is complaint 12; "12" is complaint 12 or the text "12"."""
    conditions = []
    for word in text.replace("\0", "").split():
        number = re.fullmatch(r"(#?)([0-9]{1,9})", word)
        by_number = Complaint.id == int(number[2]) if number else false()
        if number and number[1]:
            conditions.append(by_number)
        else:
            conditions.append(or_(by_number, *(c.icontains(word, autoescape=True) for c in (Complaint.title, Complaint.description, Complaint.category))))
    return query.filter(and_(true(), *conditions))


def count_views(query: Query) -> dict[str, int]:
    """Number of matches in every view, in one pass."""
    row = query.with_entities(*(func.count(case((condition, 1))) for condition in VIEWS.values())).one()
    return {view.value: n for view, n in zip(VIEWS, row)}
