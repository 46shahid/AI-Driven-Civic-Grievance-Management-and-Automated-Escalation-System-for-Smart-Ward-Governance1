from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, oauth2_scheme
from app.core.security import check_password, create_access_token, decode_access_token, hash_password
from app.models.user import User, UserRole
from app.schemas.auth import (ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, RegisterRequest, ResetPasswordRequest,
                              TokenResponse, UserOut)
from app.schemas.common import ApiResponse
from app.services import email_service, login_guard, password_service
from app.services.audit_service import log_event

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _session(user: User, message: str, signed_in_at: int | None = None) -> ApiResponse[TokenResponse]:
    token = create_access_token(str(user.id), user.role.value, user.token_version, signed_in_at)
    return ApiResponse(data=TokenResponse(access_token=token, user=UserOut.model_validate(user)), message=message)


@router.post("/register", response_model=ApiResponse[TokenResponse])
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    login_guard.limit_by_address(db, "register", login_guard.client_address(request))
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = User(name=payload.name, email=payload.email, password_hash=hash_password(payload.password), role=UserRole.CITIZEN, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return _session(user, "Registration successful")


@router.post("/login", response_model=ApiResponse[TokenResponse])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    address = login_guard.client_address(request)
    attempt = login_guard.begin_login(db, payload.email, address)
    user = db.query(User).filter(User.email == payload.email).first()
    if not check_password(payload.password, user.password_hash if user else None):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    login_guard.login_succeeded(db, payload.email, address, attempt)
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
    return _session(user, "Login successful")


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
def refresh(token: str = Depends(oauth2_scheme), current_user: User = Depends(get_current_user)):
    """A fresh token for someone still active. The session still ends SESSION_MAX_HOURS after sign-in."""
    return _session(current_user, "Session renewed", decode_access_token(token)["auth"])


@router.get("/me", response_model=ApiResponse[UserOut])
def me(current_user: User = Depends(get_current_user)):
    return ApiResponse(data=UserOut.model_validate(current_user))


@router.get("/options")
def options():
    """What the sign-in page can offer."""
    return ApiResponse(data={"resetByEmail": email_service.enabled()})


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    """The reply is the same whether or not the account exists."""
    if not email_service.enabled():
        raise HTTPException(status_code=400, detail="This installation does not send email. Ask an administrator for a reset link.")
    login_guard.limit_by_address(db, "forgot", login_guard.client_address(request))
    background.add_task(password_service.email_link, payload.email)
    return ApiResponse(message="If that address has an account, a reset link is on its way.")


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    if not password_service.use_link(db, payload.token, payload.password, login_guard.client_address(request)):
        raise HTTPException(status_code=400, detail="This link has expired or was already used. Ask for a new one.")
    return ApiResponse(message="Password changed. Sign in with the new one.")


@router.post("/change-password", response_model=ApiResponse[TokenResponse])
def change_password(payload: ChangePasswordRequest, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Ends the user's other sessions and returns a new token for this one."""
    address = login_guard.client_address(request)
    attempt = login_guard.begin_login(db, current_user.email, address)
    if not check_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is not right")
    login_guard.login_succeeded(db, current_user.email, address, attempt)
    password_service.set_password(db, current_user, payload.new_password)
    log_event(db, None, "PASSWORD_CHANGED", "Changed their password", user_id=current_user.id)
    return _session(current_user, "Password changed")


@router.post("/sign-out-everywhere")
def sign_out_everywhere(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.token_version += 1
    db.commit()
    return ApiResponse(message="Signed out on every device")
