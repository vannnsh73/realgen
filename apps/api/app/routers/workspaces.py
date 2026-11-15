from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_workspace, require_roles
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.schemas.invite import InviteOut
from app.schemas.user import UserOut
from app.schemas.workspace import WorkspaceOut, WorkspaceUpdate
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def workspace_output(workspace: Workspace) -> WorkspaceOut:
    return WorkspaceOut(id=str(workspace.id), name=workspace.name, plan=workspace.plan, settings=workspace.settings, whatsapp_config=workspace.whatsapp_config, created_at=workspace.created_at)


@router.get("/current", response_model=WorkspaceOut)
def current_workspace(workspace: Annotated[Workspace, Depends(get_current_workspace)]):
    return workspace_output(workspace)


@router.patch("/current", response_model=WorkspaceOut)
def update_workspace(data: WorkspaceUpdate, user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], workspace: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    return workspace_output(WorkspaceService.update_workspace(db, workspace, data))


@router.get("/current/members", response_model=list[UserOut])
def list_members(user: Annotated[User, Depends(get_current_user)], workspace: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    members = WorkspaceService.list_members(db, workspace.id)
    return [UserOut(id=str(member.id), name=member.name, email=member.email, role=getattr(member.role, "value", member.role), workspace_id=str(member.workspace_id), active=member.active, created_at=member.created_at) for member in members]


@router.get("/current/invites", response_model=list[InviteOut])
def list_invites(user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], workspace: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    invites = WorkspaceService.list_pending_invites(db, workspace.id)
    return [InviteOut(id=str(item.id), workspace_id=str(item.workspace_id), email=item.email, role=getattr(item.role, "value", item.role), token=item.token, invite_url=f"/invite/{item.token}", expires_at=item.expires_at, accepted_at=item.used_at, created_at=item.created_at) for item in invites]
