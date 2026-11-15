import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.models.invite import WorkspaceInvite
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.invite import InviteAccept, InviteCreate


class InviteService:
    @staticmethod
    def create_invite(db: Session, workspace_id: UUID, data: InviteCreate) -> WorkspaceInvite:
        email = str(data.email).lower().strip()
        if db.scalar(select(User).where(User.email == email)):
            raise HTTPException(status_code=400, detail="This email already has an account.")
        existing = db.scalar(select(WorkspaceInvite).where(WorkspaceInvite.workspace_id == workspace_id, WorkspaceInvite.email == email, WorkspaceInvite.is_used.is_(False), WorkspaceInvite.expires_at > datetime.now(UTC)))
        if existing:
            return existing
        invite = WorkspaceInvite(workspace_id=workspace_id, email=email, role=data.role, token=secrets.token_urlsafe(32), expires_at=datetime.now(UTC) + timedelta(days=7))
        db.add(invite)
        db.commit()
        db.refresh(invite)
        return invite

    @staticmethod
    def get_invite_by_token(db: Session, token: str) -> WorkspaceInvite:
        invite = db.scalar(select(WorkspaceInvite).where(WorkspaceInvite.token == token))
        if not invite:
            raise HTTPException(status_code=404, detail="Invite not found or invalid.")
        if invite.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
            raise HTTPException(status_code=400, detail="This invitation link has expired.")
        if invite.is_used:
            raise HTTPException(status_code=400, detail="This invitation has already been accepted.")
        return invite

    @staticmethod
    def accept_invite(db: Session, data: InviteAccept) -> tuple[User, Workspace, str, str]:
        invite = InviteService.get_invite_by_token(db, data.token)
        if db.scalar(select(User).where(User.email == invite.email)):
            raise HTTPException(status_code=400, detail="A user with this email already exists.")
        workspace = db.scalar(select(Workspace).where(Workspace.id == invite.workspace_id))
        if not workspace:
            raise HTTPException(status_code=404, detail="Target workspace does not exist.")
        user = User(workspace_id=workspace.id, name=data.name.strip(), email=invite.email, password_hash=get_password_hash(data.password), role=getattr(invite.role, "value", invite.role), active=True)
        db.add(user)
        invite.is_used = True
        invite.used_at = datetime.now(UTC)
        db.commit()
        db.refresh(user)
        role = getattr(user.role, "value", user.role)
        return user, workspace, create_access_token(str(user.id), str(workspace.id), role), create_refresh_token(str(user.id), str(workspace.id))
