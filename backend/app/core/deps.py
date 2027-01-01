"""Common FastAPI dependencies: current user, role guards."""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None or not user.is_active or payload["ver"] != user.token_version:
        raise credentials_exception
    return user


def can_view_complaint(complaint, user: User) -> bool:
    """Citizens see their own complaints, officers their assignments, heads their department, admins all."""
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.CITIZEN:
        return complaint.citizen_id == user.id
    if user.role == UserRole.OFFICER:
        return any(a.assigned_to == user.id for a in complaint.assignments)
    return complaint.department_id is not None and complaint.department_id == user.department_id


def viewable_complaint(complaint_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Path dependency: the complaint, or 404 / 403."""
    from app.models.complaint import Complaint
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if not can_view_complaint(complaint, user):
        raise HTTPException(status_code=403, detail="Not authorized to view this complaint")
    return complaint


def require_roles(*roles: UserRole):
    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return checker
