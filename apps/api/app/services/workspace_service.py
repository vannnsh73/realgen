from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invite import WorkspaceInvite
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceUpdate


class WorkspaceService:
    @staticmethod
    def get_workspace(db: Session, workspace_id: UUID) -> Workspace:
        workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_id))
        if not workspace:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
        return workspace

    @staticmethod
    def update_workspace(db: Session, workspace: Workspace, data: WorkspaceUpdate) -> Workspace:
        if data.name is not None:
            workspace.name = data.name.strip()
        if data.settings is not None:
            workspace.settings = {**workspace.settings, **data.settings}
        if data.whatsapp_config is not None:
            workspace.whatsapp_config = {**workspace.whatsapp_config, **data.whatsapp_config}
        db.commit()
        db.refresh(workspace)
        return workspace

    @staticmethod
    def list_members(db: Session, workspace_id: UUID) -> list[User]:
        return db.scalars(select(User).where(User.workspace_id == workspace_id).order_by(User.created_at)).all()

    @staticmethod
    def list_pending_invites(db: Session, workspace_id: UUID) -> list[WorkspaceInvite]:
        return db.scalars(select(WorkspaceInvite).where(WorkspaceInvite.workspace_id == workspace_id, WorkspaceInvite.is_used.is_(False))).all()
