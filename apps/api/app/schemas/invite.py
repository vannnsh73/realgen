from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.models.user import UserRole


class InviteCreate(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.AGENT


class InviteAccept(BaseModel):
    token: str
    name: str
    password: str


class InviteOut(BaseModel):
    id: str
    workspace_id: str
    email: EmailStr
    role: UserRole
    token: str
    invite_url: str
    expires_at: datetime
    accepted_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True
