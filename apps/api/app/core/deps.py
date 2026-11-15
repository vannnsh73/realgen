from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User, UserRole
from app.models.workspace import Workspace


async def get_token_from_request(request: Request, access_token: str | None = Cookie(default=None), authorization: str | None = Header(default=None)) -> str:
    if access_token:
        return access_token
    if authorization and authorization.startswith("Bearer "):
        return authorization.split(" ", 1)[1]
    raise HTTPException(status_code=401, detail="Not authenticated")


def get_current_user(token: Annotated[str, Depends(get_token_from_request)], db: Annotated[Session, Depends(get_db)]) -> User:
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid or expired access token")
    try:
        user_id, workspace_id = UUID(payload["sub"]), UUID(payload["workspace_id"])
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Malformed authentication token") from exc
    user = db.scalar(select(User).where(User.id == user_id, User.workspace_id == workspace_id))
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def get_current_workspace(current_user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]) -> Workspace:
    workspace = db.scalar(select(Workspace).where(Workspace.id == current_user.workspace_id))
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


def require_roles(allowed_roles: list[UserRole]):
    def role_checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Operation not permitted for this role")
        return current_user

    return role_checker
