from typing import Optional
from pydantic import BaseModel, EmailStr
from app.schemas.user import UserOut
from app.schemas.workspace import WorkspaceOut


class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    workspace_name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    user: UserOut
    workspace: WorkspaceOut
    message: str = "Authentication successful"


class TokenPayload(BaseModel):
    sub: str
    workspace_id: str
    role: str
    type: str
    exp: int
