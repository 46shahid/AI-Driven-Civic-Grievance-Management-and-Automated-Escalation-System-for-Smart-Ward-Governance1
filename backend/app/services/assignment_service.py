"""
Rule-based department assignment + officer selection (Requirement #15).
No ML model is used for routing.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.department import Department
from app.models.user import User, UserRole
from app.models.complaint import Complaint
from app.models.complaint_assignment import ComplaintAssignment, AssignmentStatus
from app.services.settings_service import get_setting_float

CATEGORY_TO_DEPARTMENT = {
    "Pothole": "Roads & Infrastructure",
    "Road Damage": "Roads & Infrastructure",
    "Garbage": "Sanitation",
    "Broken Streetlight": "Electrical",
    "Water Leakage": "Water Supply",
    "Drainage": "Drainage",
    "Fallen Tree": "Parks & Emergency Services",
    "Damaged Road Sign": "Roads & Infrastructure",
}

DEFAULT_DEPARTMENT = "General Civic Services"


def resolve_department(db: Session, category: str) -> Department:
    dept_name = CATEGORY_TO_DEPARTMENT.get(category, DEFAULT_DEPARTMENT)
    dept = db.query(Department).filter(Department.name == dept_name).first()
    if not dept:
        dept = db.query(Department).filter(Department.name == DEFAULT_DEPARTMENT).first()
    return dept


def _pick_officer(db: Session, department_id: int) -> User | None:
    """Simple least-loaded round robin: officer in dept with fewest open assignments."""
    officers = (
        db.query(User)
        .filter(User.role == UserRole.OFFICER, User.department_id == department_id, User.is_active.is_(True))
        .all()
    )
    if not officers:
        return None

    def open_load(officer: User) -> int:
        return (
            db.query(ComplaintAssignment)
            .filter(
                ComplaintAssignment.assigned_to == officer.id,
                ComplaintAssignment.assignment_status.in_(
                    [AssignmentStatus.ASSIGNED, AssignmentStatus.ACKNOWLEDGED, AssignmentStatus.IN_PROGRESS]
                ),
            )
            .count()
        )

    return min(officers, key=open_load)


def assign_complaint(db: Session, complaint: Complaint) -> ComplaintAssignment | None:
    department = resolve_department(db, complaint.category)
    if not department:
        return None
    complaint.department_id = department.id

    officer = _pick_officer(db, department.id)
    if not officer:
        db.commit()
        return None

    ack_hours = get_setting_float(db, "ACKNOWLEDGEMENT_DEADLINE_HOURS")
    assignment = ComplaintAssignment(
        complaint_id=complaint.id,
        assigned_to=officer.id,
        assigned_at=utcnow(),
        assignment_status=AssignmentStatus.ASSIGNED,
        acknowledgement_deadline=utcnow() + timedelta(hours=ack_hours),
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


RESOLUTION_HOURS_KEY = {
    "CRITICAL": "CRITICAL_RESOLUTION_HOURS", "HIGH": "HIGH_RESOLUTION_HOURS",
    "MEDIUM": "MEDIUM_RESOLUTION_HOURS", "LOW": "LOW_RESOLUTION_HOURS",
}
WAITING_STATES = ("SUBMITTED", "AI_ANALYZED")


def open_load(db: Session, officer_id: int) -> int:
    return (
        db.query(ComplaintAssignment)
        .filter(ComplaintAssignment.assigned_to == officer_id,
                ComplaintAssignment.assignment_status.in_(
                    [AssignmentStatus.ASSIGNED, AssignmentStatus.ACKNOWLEDGED, AssignmentStatus.IN_PROGRESS]))
        .count()
    )


def has_active_assignment(db: Session, complaint_id: int) -> bool:
    return (
        db.query(ComplaintAssignment)
        .filter(ComplaintAssignment.complaint_id == complaint_id,
                ComplaintAssignment.assignment_status != AssignmentStatus.RESOLVED)
        .first() is not None
    )


def assign_to_officer(db: Session, complaint: Complaint, officer: User) -> ComplaintAssignment:
    """Assign to a chosen officer with both deadlines set; the complaint moves to the officer's department."""
    from app.models.complaint import ComplaintStatus
    now = utcnow()
    priority = getattr(complaint.priority, "value", complaint.priority) or "MEDIUM"
    assignment = ComplaintAssignment(
        complaint_id=complaint.id, assigned_to=officer.id, assigned_at=now,
        assignment_status=AssignmentStatus.ASSIGNED,
        acknowledgement_deadline=now + timedelta(hours=get_setting_float(db, "ACKNOWLEDGEMENT_DEADLINE_HOURS")),
        resolution_deadline=now + timedelta(hours=get_setting_float(db, RESOLUTION_HOURS_KEY.get(priority, "MEDIUM_RESOLUTION_HOURS"))),
    )
    db.add(assignment)
    complaint.department_id = officer.department_id
    complaint.status = ComplaintStatus.ASSIGNED
    db.commit()
    db.refresh(assignment)
    return assignment


def assign_waiting(db: Session, department_id: int | None = None) -> int:
    """Give complaints that are waiting for an officer to the least-loaded officer of their department."""
    from app.services import email_updates
    from app.services.audit_service import log_event
    from app.services.notification_service import notify
    q = db.query(Complaint).filter(Complaint.status.in_(WAITING_STATES), Complaint.department_id.isnot(None))
    if department_id is not None:
        q = q.filter(Complaint.department_id == department_id)
    n = 0
    for c in q.order_by(Complaint.created_at).all():
        if has_active_assignment(db, c.id):
            continue
        officer = _pick_officer(db, c.department_id)
        if not officer:
            continue
        assign_to_officer(db, c, officer)
        log_event(db, c.id, "DEPARTMENT_ASSIGNED", f"Waiting complaint assigned automatically to {officer.name} once an officer was available.", add_status_history=True)
        notify(db, officer.id, "ASSIGNMENT", "New complaint assigned to you", f"Complaint #{c.id} ({c.title}) has been assigned to you.", complaint_id=c.id)
        email_updates.queue(db, c, "assigned")
        n += 1
    return n
