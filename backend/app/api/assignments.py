"""
Assignment + authority acknowledgement endpoints (Requirement #16 - mandatory module)
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.database import get_db
from app.core.deps import can_view_complaint, get_current_user, require_roles, viewable_complaint
from app.models.user import User, UserRole
from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment, AssignmentStatus
from app.schemas.assignment import AssignmentOut, AcknowledgeRequest, ReassignRequest, ManualAssignRequest
from app.schemas.common import ApiResponse
from app.services.assignment_service import assign_complaint, assign_to_officer, has_active_assignment, open_load, _pick_officer
from app.services import email_updates
from app.services.audit_service import log_event
from app.services.notification_service import notify
from app.services.settings_service import get_setting_float

router = APIRouter(prefix="/api/complaints", tags=["assignments"])

RESOLUTION_HOURS_BY_PRIORITY = {
    "CRITICAL": "CRITICAL_RESOLUTION_HOURS", "HIGH": "HIGH_RESOLUTION_HOURS",
    "MEDIUM": "MEDIUM_RESOLUTION_HOURS", "LOW": "LOW_RESOLUTION_HOURS",
}


def _latest_assignment(db: Session, complaint_id: int) -> ComplaintAssignment:
    a = db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == complaint_id).order_by(ComplaintAssignment.id.desc()).first()
    if not a:
        raise HTTPException(status_code=404, detail="No assignment found for this complaint")
    return a


@router.get("/{complaint_id}/assignable-officers")
def assignable_officers(complaint_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    """Officers who can take this complaint: all active officers for an admin, the head's own officers for a head."""
    from app.models.department import Department
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    q = db.query(User).filter(User.role == UserRole.OFFICER, User.is_active.is_(True))
    if current_user.role == UserRole.DEPARTMENT_HEAD:
        q = q.filter(User.department_id == current_user.department_id)
    depts = {d.id: d.name for d in db.query(Department).all()}
    officers = [{"id": u.id, "name": u.name, "email": u.email, "departmentId": u.department_id,
                 "department": depts.get(u.department_id, "-"), "openComplaints": open_load(db, u.id),
                 "sameDepartment": u.department_id == complaint.department_id} for u in q.all()]
    officers.sort(key=lambda o: (not o["sameDepartment"], o["openComplaints"]))
    return ApiResponse(data={"complaintDepartmentId": complaint.department_id,
                             "complaintDepartment": depts.get(complaint.department_id, "-"), "officers": officers})


@router.post("/{complaint_id}/assign", response_model=ApiResponse[AssignmentOut])
def manual_assign(complaint_id: int, payload: ManualAssignRequest | None = None, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    """Assign a complaint that is waiting for an officer, to a chosen officer or the least-loaded one."""
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if has_active_assignment(db, complaint_id):
        raise HTTPException(status_code=400, detail="Complaint already has an officer; use reassign instead")
    if current_user.role == UserRole.DEPARTMENT_HEAD and complaint.department_id not in (None, current_user.department_id):
        raise HTTPException(status_code=403, detail="Complaint belongs to another department")

    officer_id = payload.officer_id if payload else None
    if officer_id is not None:
        officer = db.query(User).filter(User.id == officer_id, User.role == UserRole.OFFICER, User.is_active.is_(True)).first()
        if not officer:
            raise HTTPException(status_code=400, detail="Not an active officer")
        if current_user.role == UserRole.DEPARTMENT_HEAD and officer.department_id != current_user.department_id:
            raise HTTPException(status_code=403, detail="Officer belongs to another department")
    else:
        officer = _pick_officer(db, complaint.department_id) if complaint.department_id else None
        if not officer:
            raise HTTPException(status_code=400, detail="No officer in this department; choose one from another department")

    assignment = assign_to_officer(db, complaint, officer)
    log_event(db, complaint.id, "DEPARTMENT_ASSIGNED", f"Manually assigned to {officer.name} by {current_user.name}.", user_id=current_user.id, add_status_history=True)
    notify(db, officer.id, "ASSIGNMENT", "Complaint assigned to you", f"Complaint #{complaint.id} ({complaint.title}) has been assigned to you.", complaint_id=complaint.id)
    email_updates.queue(db, complaint, "assigned")
    return ApiResponse(data=AssignmentOut.model_validate(assignment), message=f"Assigned to {officer.name}")


@router.get("/{complaint_id}/assignment", response_model=ApiResponse[AssignmentOut])
def get_assignment(complaint_id: int, complaint: Complaint = Depends(viewable_complaint), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    assignment = _latest_assignment(db, complaint_id)
    return ApiResponse(data=AssignmentOut.model_validate(assignment))


@router.post("/{complaint_id}/acknowledge", response_model=ApiResponse[AssignmentOut])
def acknowledge(complaint_id: int, payload: AcknowledgeRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.OFFICER, UserRole.ADMIN))):
    """
    THE core authority-accountability action: an officer explicitly confirms
    they received the complaint. Timestamp + officer id are persisted, the
    citizen is notified, and an audit trail entry is created.
    """
    assignment = _latest_assignment(db, complaint_id)
    if assignment.assigned_to != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only the assigned officer can acknowledge this complaint")
    if assignment.acknowledged_at is not None:
        raise HTTPException(status_code=400, detail="Complaint already acknowledged")

    now = utcnow()
    assignment.acknowledged_at = now
    assignment.acknowledged_by = current_user.id
    assignment.assignment_status = AssignmentStatus.ACKNOWLEDGED

    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    complaint.status = ComplaintStatus.ACKNOWLEDGED
    resolution_key = RESOLUTION_HOURS_BY_PRIORITY.get(complaint.priority.value if complaint.priority else "MEDIUM", "MEDIUM_RESOLUTION_HOURS")
    assignment.resolution_deadline = now + timedelta(hours=get_setting_float(db, resolution_key))
    db.commit()
    db.refresh(assignment)

    log_event(
        db, complaint.id, "COMPLAINT_ACKNOWLEDGED",
        f"Received & Acknowledged by Officer (user #{current_user.id}) at {now.isoformat()}.",
        user_id=current_user.id, add_status_history=True,
    )
    notify(db, complaint.citizen_id, "ACKNOWLEDGEMENT", "Complaint acknowledged", "Your complaint has been received and acknowledged by the assigned officer.", complaint_id=complaint.id)
    return ApiResponse(data=AssignmentOut.model_validate(assignment), message="Complaint acknowledged")


@router.get("/{complaint_id}/acknowledgement")
def get_acknowledgement(complaint_id: int, complaint: Complaint = Depends(viewable_complaint), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    assignment = _latest_assignment(db, complaint_id)
    return ApiResponse(data={
        "acknowledged": assignment.acknowledged_at is not None,
        "acknowledgedAt": assignment.acknowledged_at,
        "acknowledgedBy": assignment.acknowledged_by,
        "acknowledgementDeadline": assignment.acknowledgement_deadline,
    })


@router.post("/{complaint_id}/reassign", response_model=ApiResponse[AssignmentOut])
def reassign(complaint_id: int, payload: ReassignRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.DEPARTMENT_HEAD, UserRole.ADMIN))):
    """Hand the complaint to another officer with fresh deadlines. Also the way out of an escalation."""
    from app.services.escalation_service import close_open_escalations
    assignment = _latest_assignment(db, complaint_id)
    complaint = assignment.complaint
    if not can_view_complaint(complaint, current_user):
        raise HTTPException(status_code=403, detail="Complaint belongs to another department")
    if complaint.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Complaint is already finished")
    officer = db.query(User).filter(User.id == payload.new_officer_id, User.role == UserRole.OFFICER, User.is_active.is_(True)).first()
    if not officer:
        raise HTTPException(status_code=400, detail="Not an active officer")
    if current_user.role == UserRole.DEPARTMENT_HEAD and officer.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Officer belongs to another department")
    old_officer = assignment.assigned_to
    complaint.status = ComplaintStatus.ASSIGNED
    complaint.department_id = officer.department_id
    priority_key = RESOLUTION_HOURS_BY_PRIORITY.get(complaint.priority.value if complaint.priority else "MEDIUM", "MEDIUM_RESOLUTION_HOURS")
    assignment.resolution_deadline = utcnow() + timedelta(hours=get_setting_float(db, priority_key))
    close_open_escalations(db, complaint_id)
    assignment.assigned_to = payload.new_officer_id
    assignment.assignment_status = AssignmentStatus.ASSIGNED
    assignment.acknowledged_at = None
    assignment.acknowledged_by = None
    assignment.acknowledgement_deadline = utcnow() + timedelta(hours=get_setting_float(db, "ACKNOWLEDGEMENT_DEADLINE_HOURS"))
    db.commit()
    db.refresh(assignment)
    log_event(db, complaint_id, "COMPLAINT_REASSIGNED", payload.reason or f"Reassigned from officer #{old_officer} to #{payload.new_officer_id}.", user_id=current_user.id, add_status_history=True)
    notify(db, payload.new_officer_id, "ASSIGNMENT", "Complaint reassigned to you", f"Complaint #{complaint_id} has been reassigned to you.", complaint_id=complaint_id)
    return ApiResponse(data=AssignmentOut.model_validate(assignment), message="Complaint reassigned")
