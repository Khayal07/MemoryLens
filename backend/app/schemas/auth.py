"""Auth request/response DTOs."""

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import SafeText


class RegisterRequest(BaseModel):
    email: EmailStr
    password: SafeText = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: SafeText = Field(max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(max_length=2048)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
