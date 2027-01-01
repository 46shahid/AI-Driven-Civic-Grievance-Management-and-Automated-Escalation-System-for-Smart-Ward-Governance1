from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.database import get_db
from app.core.deps import can_view_complaint, require_roles, viewable_complaint
from app.models.user import User, UserRole
from app.models.complaint import Complaint, ComplaintStatus
from app.models.complaint_assignment import ComplaintAssignment, AssignmentStatus
from app.models.resolution import Resolution
from app.schemas.resolution import ResolveComplaintRequest, ResolutionOut, ReopenComplaintRequest
from app.schemas.common import ApiResponse
from app.services import email_updates
from app.services.audit_service import log_event
from app.services.notification_service import notify

router = APIRouter(prefix="/api/complaints", tags=["resolutions"])


@router.post("/{complaint_id}/resolve", response_model=ApiResponse[ResolutionOut])
def resolve_complaint(complaint_id: int, payload: ResolveComplaintRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.OFFICER, UserRole.ADMIN))):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")

    if not can_view_complaint(complaint, current_user):
        raise HTTPException(status_code=403, detail="Only the assigned officer can resolve this complaint")
    if complaint.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED):
        raise HTTPException(status_code=400, detail="Complaint is already resolved")
    from app.services.evidence_service import check_evidence
    evidence_check, evidence_hash = check_evidence(db, complaint_id, payload.evidence_url)
    resolution = db.query(Resolution).filter(Resolution.complaint_id == complaint_id).first()
    if resolution:  # resolving again after the citizen reopened it: the latest resolution replaces the old one
        resolution.resolved_by, resolution.description = current_user.id, payload.description
        resolution.evidence_url, resolution.created_at = payload.evidence_url, utcnow()
    else:
        resolution = Resolution(complaint_id=complaint_id, resolved_by=current_user.id, description=payload.description, evidence_url=payload.evidence_url)
        db.add(resolution)

    resolution.evidence_check, resolution.evidence_hash = evidence_check, evidence_hash
    complaint.status = ComplaintStatus.RESOLVED
    complaint.resolved_at = utcnow()

    assignment = db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == complaint_id).order_by(ComplaintAssignment.id.desc()).first()
    if assignment:
        assignment.assignment_status = AssignmentStatus.RESOLVED
    from app.services.escalation_service import close_open_escalations
    close_open_escalations(db, complaint_id)
    db.commit()
    db.refresh(resolution)

    log_event(db, complaint_id, "RESOLUTION_SUBMITTED", "Resolution evidence submitted by officer.", user_id=current_user.id, add_status_history=True)
    if evidence_check in ("same_as_report", "reused_evidence"):
        log_event(db, complaint_id, "EVIDENCE_FLAGGED", "The evidence photo closely matches " + ("the citizen's original photo." if evidence_check == "same_as_report" else "evidence used for another complaint."), user_id=current_user.id)
    log_event(db, complaint_id, "COMPLAINT_RESOLVED", "Complaint marked resolved.", user_id=current_user.id, add_status_history=True)
    notify(db, complaint.citizen_id, "RESOLUTION", "Complaint resolved", "Your complaint has been resolved. Please review the resolution evidence.", complaint_id=complaint_id)
    email_updates.queue(db, complaint, "resolved")
    return ApiResponse(data=ResolutionOut.model_validate(resolution), message="Complaint resolved")


@router.get("/{complaint_id}/resolution", response_model=ApiResponse[ResolutionOut])
def get_resolution(complaint_id: int, db: Session = Depends(get_db), complaint: Complaint = Depends(viewable_complaint)):
    resolution = db.query(Resolution).filter(Resolution.complaint_id == complaint_id).first()
    if not resolution:
        raise HTTPException(status_code=404, detail="No resolution recorded yet")
    return ApiResponse(data=ResolutionOut.model_validate(resolution))


@router.post("/{complaint_id}/close")
def close_complaint(complaint_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.CITIZEN, UserRole.ADMIN))):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if current_user.role == UserRole.CITIZEN and complaint.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    if complaint.status != ComplaintStatus.RESOLVED:
        raise HTTPException(status_code=400, detail="Only a resolved complaint can be closed")
    complaint.status = ComplaintStatus.CLOSED
    db.commit()
    log_event(db, complaint_id, "COMPLAINT_CLOSED", "Citizen confirmed resolution and closed the complaint.", user_id=current_user.id, add_status_history=True)
    assignment = db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == complaint_id).order_by(ComplaintAssignment.id.desc()).first()
    if assignment:
        notify(db, assignment.assigned_to, "STATUS", "Citizen confirmed the fix", f"Complaint #{complaint_id} was confirmed fixed and closed by the citizen.", complaint_id=complaint_id)
    return ApiResponse(message="Complaint closed")


@router.post("/{complaint_id}/reopen")
def reopen_complaint(complaint_id: int, payload: ReopenComplaintRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.CITIZEN, UserRole.ADMIN))):
    """The citizen says the issue is not fixed: send it back to the officer with a fresh deadline."""
    from datetime import timedelta
    from app.services.settings_service import get_setting_float
    from app.workers.scheduler import RESOLUTION_HOURS_BY_PRIORITY, _department_head

    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if current_user.role == UserRole.CITIZEN and complaint.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    if complaint.status != ComplaintStatus.RESOLVED:
        raise HTTPException(status_code=400, detail="Only a resolved complaint can be reopened")

    now = utcnow()
    assignment = db.query(ComplaintAssignment).filter(ComplaintAssignment.complaint_id == complaint_id).order_by(ComplaintAssignment.id.desc()).first()
    complaint.status = ComplaintStatus.IN_PROGRESS
    complaint.resolved_at = None
    if assignment:
        assignment.assignment_status = AssignmentStatus.IN_PROGRESS
        key = RESOLUTION_HOURS_BY_PRIORITY.get(getattr(complaint.priority, "value", complaint.priority) or "MEDIUM", "MEDIUM_RESOLUTION_HOURS")
        assignment.resolution_deadline = now + timedelta(hours=get_setting_float(db, key))
    db.commit()

    log_event(db, complaint_id, "COMPLAINT_REOPENED", f"Citizen reported the issue is not fixed: {payload.reason}", user_id=current_user.id, add_status_history=True)
    if assignment:
        notify(db, assignment.assigned_to, "REOPENED", "Complaint reopened by citizen",
               f"Complaint #{complaint_id} ({complaint.title}) was reopened: {payload.reason}", complaint_id=complaint_id)
    head = _department_head(db, complaint.department_id) if complaint.department_id else None
    if head:
        notify(db, head.id, "REOPENED", "Complaint reopened by citizen",
               f"Complaint #{complaint_id} was reported as not fixed and sent back to the officer.", complaint_id=complaint_id)
    email_updates.queue(db, complaint, "reopened")
    return ApiResponse(message="Complaint reopened and sent back to the officer")
