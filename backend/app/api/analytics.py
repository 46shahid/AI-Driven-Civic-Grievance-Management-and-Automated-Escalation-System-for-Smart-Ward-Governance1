from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.user import User, UserRole
from app.models.complaint import Complaint, ComplaintStatus
from app.models.department import Department
from app.models.escalation import Escalation
from app.models.complaint_assignment import ComplaintAssignment
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _scope(db: Session, current_user: User):
    q = db.query(Complaint)
    if current_user.role == UserRole.DEPARTMENT_HEAD:
        q = q.filter(Complaint.department_id == current_user.department_id)
    return q


@router.get("/complaints")
def complaints_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    q = _scope(db, current_user)
    by_category = dict(q.with_entities(Complaint.category, func.count(Complaint.id)).group_by(Complaint.category).all())
    six_months_ago = datetime.utcnow() - timedelta(days=180)
    monthly = (
        db.query(func.strftime("%Y-%m", Complaint.created_at), func.count(Complaint.id))
        .filter(Complaint.created_at >= six_months_ago)
        .group_by(func.strftime("%Y-%m", Complaint.created_at))
        .all()
    )
    return ApiResponse(data={"byCategory": by_category, "monthlyTrend": dict(monthly)})


@router.get("/departments")
def department_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    rows = (
        db.query(Department.name, func.count(Complaint.id))
        .outerjoin(Complaint, Complaint.department_id == Department.id)
        .group_by(Department.name)
        .all()
    )
    return ApiResponse(data={"complaintsByDepartment": dict(rows)})


@router.get("/status")
def status_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    q = _scope(db, current_user)
    rows = q.with_entities(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status).all()
    return ApiResponse(data={"byStatus": {k.value: v for k, v in rows}})


@router.get("/priority")
def priority_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    q = _scope(db, current_user)
    rows = q.with_entities(Complaint.priority, func.count(Complaint.id)).group_by(Complaint.priority).all()
    return ApiResponse(data={"byPriority": {(k.value if k else "UNSET"): v for k, v in rows}})


@router.get("/escalations")
def escalation_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    query = db.query(Escalation)
    if current_user.role == UserRole.DEPARTMENT_HEAD:
        query = query.filter(Escalation.to_user_id == current_user.id)
    total = query.count()
    open_count = query.filter(Escalation.status == "OPEN").count()
    return ApiResponse(data={"totalEscalations": total, "openEscalations": open_count})


@router.get("/wards")
def ward_analytics(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    """Complaint load per ward: total, open, resolved and escalated."""
    from app.services.ward_service import ward_summary
    return ApiResponse(data=ward_summary(db))


# ---------------------------------------------------------------- predictive SLA risk
@router.get("/sla-risk")
def sla_risk_overview(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD))):
    """Model status, the current threshold and the open complaints ranked by predicted breach risk."""
    from app.services.sla_risk_service import model_summary, CLOSED_STATES
    from app.services.settings_service import get_setting, get_setting_float
    q = _scope(db, current_user).filter(Complaint.breach_risk.isnot(None), Complaint.status.notin_(CLOSED_STATES))
    top = q.order_by(Complaint.breach_risk.desc()).limit(20).all()
    threshold = get_setting_float(db, "PREDICTIVE_ESCALATION_THRESHOLD")
    return ApiResponse(data={
        "model": model_summary(),
        "enabled": str(get_setting(db, "PREDICTIVE_ESCALATION_ENABLED")).lower() in ("1", "true", "yes", "on"),
        "threshold": threshold,
        "openAboveThreshold": q.filter(Complaint.breach_risk >= threshold).count(),
        "topOpen": [{"id": c.id, "title": c.title, "category": c.category, "status": c.status.value,
                     "risk": c.breach_risk, "method": c.breach_risk_method} for c in top],
    })


@router.post("/sla-risk/retrain")
def sla_risk_retrain(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    """Relearn the risk model now and re-score every open complaint."""
    from app.services.sla_risk_service import train, rescore_open
    summary = train(db)
    rescored = rescore_open(db)
    return ApiResponse(data={"model": summary, "rescoredOpenComplaints": rescored}, message="Risk model retrained")
