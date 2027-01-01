from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import require_roles, get_current_user
from app.models.user import User, UserRole
from app.models.system_setting import SystemSetting
from app.schemas.settings import SettingOut, SettingUpdate
from app.schemas.common import ApiResponse
from app.services.settings_service import DEFAULTS, ensure_default_settings, set_setting, validate_setting
from app.services.audit_service import log_event

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=ApiResponse[list[SettingOut]])
def list_settings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    ensure_default_settings(db)
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    data = [SettingOut.model_validate(r) for r in rows]
    for d in data:
        if d.key == "AI_MODE":
            d.value = get_settings().AI_MODE
    return ApiResponse(data=data)


@router.put("/{key}", response_model=ApiResponse[SettingOut])
def update_setting(key: str, payload: SettingUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_roles(UserRole.ADMIN))):
    if key not in DEFAULTS:
        raise HTTPException(status_code=404, detail="Unknown setting")
    try:
        value = validate_setting(key, payload.value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    row = set_setting(db, key, value)
    if key == "SCHEDULER_INTERVAL_MINUTES":
        from app.workers.scheduler import set_interval
        set_interval(float(value))
    log_event(db, None, "SETTING_UPDATED", f"Setting {key} updated to {payload.value}.", user_id=current_user.id)
    return ApiResponse(data=SettingOut.model_validate(row), message="Setting updated")
