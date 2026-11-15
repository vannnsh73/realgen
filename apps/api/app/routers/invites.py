from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_workspace, require_roles
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.routers.auth import set_auth_cookies
from app.schemas.auth import AuthResponse
from app.schemas.invite import InviteAccept, InviteCreate, InviteOut
from app.schemas.user import UserOut
from app.schemas.workspace import WorkspaceOut
from app.services.invite_service import InviteService

router = APIRouter(prefix="/invites", tags=["Invites"])


def invite_output(invite) -> InviteOut:
    return InviteOut(id=str(invite.id), workspace_id=str(invite.workspace_id), email=invite.email, role=getattr(invite.role, "value", invite.role), token=invite.token, invite_url=f"/invite/{invite.token}", expires_at=invite.expires_at, accepted_at=invite.used_at, created_at=invite.created_at)


@router.post("", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
def create_invite(data: InviteCreate, user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], workspace: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    return invite_output(InviteService.create_invite(db, workspace.id, data))


@router.get("/{token}")
def invite_preview(token: str, db: Annotated[Session, Depends(get_db)]):
    invite = InviteService.get_invite_by_token(db, token)
    workspace = db.get(Workspace, invite.workspace_id)
    return {"email": invite.email, "role": invite.role, "workspace_name": workspace.name if workspace else "Unknown Agency", "expires_at": invite.expires_at}


@router.post("/accept", response_model=AuthResponse)
def accept_invite(data: InviteAccept, response: Response, db: Annotated[Session, Depends(get_db)]):
    user, workspace, access_token, refresh_token = InviteService.accept_invite(db, data)
    set_auth_cookies(response, access_token, refresh_token)
    return AuthResponse(user=UserOut(id=str(user.id), name=user.name, email=user.email, role=getattr(user.role, "value", user.role), workspace_id=str(user.workspace_id), active=user.active, created_at=user.created_at), workspace=WorkspaceOut(id=str(workspace.id), name=workspace.name, plan=workspace.plan, settings=workspace.settings, whatsapp_config=workspace.whatsapp_config, created_at=workspace.created_at), message="Invite accepted successfully")
