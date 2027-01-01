"""Admin-only user & department management."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.department import Department
from app.schemas.user import UserCreateByAdmin, UserUpdate
from app.schemas.department import DepartmentCreate, DepartmentOut
from app.schemas.auth import UserOut
from app.schemas.common import ApiResponse
from app.services.audit_service import log_event
from app.services.password_service import create_link

ADMIN_LINK_HOURS = 24

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=ApiResponse[list[UserOut]])
def list_users(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return ApiResponse(data=[UserOut.model_validate(u) for u in users])


@router.post("/users", response_model=ApiResponse[UserOut])
def create_user(payload: UserCreateByAdmin, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already exists")
    user = User(name=payload.name, email=payload.email, password_hash=hash_password(payload.password), role=payload.role, department_id=payload.department_id, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    picked = _pick_up_waiting(db, user)
    return ApiResponse(data=UserOut.model_validate(user), message="User created" + (f"; {picked} waiting complaint(s) assigned" if picked else ""))


@router.put("/users/{user_id}", response_model=ApiResponse[UserOut])
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    if payload.is_active is False:
        user.token_version += 1  # old sessions must not come back if the account is enabled again
    db.commit()
    db.refresh(user)
    picked = _pick_up_waiting(db, user)
    return ApiResponse(data=UserOut.model_validate(user), message="User updated" + (f"; {picked} waiting complaint(s) assigned" if picked else ""))


@router.post("/users/{user_id}/reset-link")
def create_reset_link(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    """A one-time link to hand to the user, for installations without email."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Enable this account first")
    link = create_link(db, user, ADMIN_LINK_HOURS * 60, created_by=current_user.id)
    log_event(db, None, "PASSWORD_RESET_LINK", f"Created a password reset link for user #{user.id}", user_id=current_user.id)
    return ApiResponse(data={"link": link, "hours": ADMIN_LINK_HOURS}, message="Reset link created")


def _pick_up_waiting(db: Session, user: User) -> int:
    """A new or re-activated officer takes the complaints waiting in their department."""
    from app.services.assignment_service import assign_waiting
    if user.role == UserRole.OFFICER and user.is_active and user.department_id:
        return assign_waiting(db, user.department_id)
    return 0


@router.get("/departments", response_model=ApiResponse[list[DepartmentOut]])
def list_departments(db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DEPARTMENT_HEAD, UserRole.OFFICER, UserRole.CITIZEN))):
    depts = db.query(Department).order_by(Department.name).all()
    return ApiResponse(data=[DepartmentOut.model_validate(d) for d in depts])


@router.post("/departments", response_model=ApiResponse[DepartmentOut])
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    if db.query(Department).filter(Department.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Department already exists")
    dept = Department(name=payload.name, description=payload.description)
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return ApiResponse(data=DepartmentOut.model_validate(dept), message="Department created")
