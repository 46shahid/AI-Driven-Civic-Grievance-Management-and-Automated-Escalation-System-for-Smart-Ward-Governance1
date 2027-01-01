from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field
from app.models.user import UserRole


def _fits_bcrypt(value: str) -> str:
    if len(value.encode()) > 72:  # bcrypt ignores everything after this
        raise ValueError("Password is too long")
    return value


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: NewPassword


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: NewPassword


class LinkRequest(BaseModel):
    token: str = Field(min_length=20, max_length=1000)


class EmailUpdatesRequest(BaseModel):
    enabled: bool


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: NewPassword


class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: UserRole
    department_id: int | None = None
    is_active: bool
    email_confirmed: bool = False
    email_updates: bool = True

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
