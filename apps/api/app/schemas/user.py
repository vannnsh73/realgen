from datetime import datetime
from pydantic import BaseModel, EmailStr


class UserBase(BaseModel):
    name: str
    email: EmailStr
    role: str = "agent"


class UserOut(UserBase):
    id: str
    workspace_id: str
    active: bool
    created_at: datetime

    class Config:
        from_attributes = True
