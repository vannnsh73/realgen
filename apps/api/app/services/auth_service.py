import secrets
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.schemas.auth import LoginRequest, SignupRequest


class AuthService:
    @staticmethod
    def signup(db: Session, data: SignupRequest) -> tuple[User, Workspace, str, str]:
        email = str(data.email).lower().strip()
        if db.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(status_code=400, detail="A user with this email address already exists.")
        workspace = Workspace(name=data.workspace_name.strip(), key=secrets.token_urlsafe(9), settings={"city": "Jaipur", "auto_assign": True, "round_robin_index": 0, "response_time_sla_seconds": 60, "webhook_key": secrets.token_urlsafe(24)}, whatsapp_config=None)
        db.add(workspace)
        db.flush()
        user = User(workspace_id=workspace.id, name=data.name.strip(), email=email, password_hash=get_password_hash(data.password), role=UserRole.OWNER, active=True)
        db.add(user)
        db.commit()
        db.refresh(workspace)
        db.refresh(user)
        role = getattr(user.role, "value", user.role)
        return user, workspace, create_access_token(str(user.id), str(workspace.id), role), create_refresh_token(str(user.id), str(workspace.id))

    @staticmethod
    def login(db: Session, data: LoginRequest) -> tuple[User, Workspace, str, str]:
        email = str(data.email).lower().strip()
        user = db.scalar(select(User).where(User.email == email))
        if not user or not verify_password(data.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password.")
        if not user.active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")
        workspace = db.scalar(select(Workspace).where(Workspace.id == user.workspace_id))
        if not workspace:
            raise HTTPException(status_code=404, detail="Assigned workspace not found.")
        role = getattr(user.role, "value", user.role)
        return user, workspace, create_access_token(str(user.id), str(workspace.id), role), create_refresh_token(str(user.id), str(workspace.id))

    @staticmethod
    def refresh_tokens(db: Session, token: str) -> tuple[User, str, str]:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
        try:
            user_id, workspace_id = payload["sub"], payload["workspace_id"]
        except KeyError as exc:
            raise HTTPException(status_code=401, detail="Malformed refresh token.") from exc
        try:
            parsed_user_id, parsed_workspace_id = UUID(user_id), UUID(workspace_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=401, detail="Malformed refresh token.") from exc
        user = db.scalar(select(User).where(User.id == parsed_user_id, User.workspace_id == parsed_workspace_id))
        if not user or not user.active:
            raise HTTPException(status_code=401, detail="User not found or inactive.")
        role = getattr(user.role, "value", user.role)
        return user, create_access_token(str(user.id), str(user.workspace_id), role), create_refresh_token(str(user.id), str(user.workspace_id))
