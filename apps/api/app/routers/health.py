from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_workspace
from app.models.lead import Lead
from app.models.user import User, UserRole
from app.models.workspace import Workspace

router = APIRouter(tags=["Health & System"])


@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "realgen-api", "version": "0.1.0"}


@router.get("/test/leads")
def get_tenant_leads_for_testing(user: Annotated[User, Depends(get_current_user)], workspace: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    query = select(Lead).where(Lead.workspace_id == workspace.id)
    if user.role == UserRole.AGENT:
        query = query.where(Lead.assigned_to == user.id)
    leads = db.scalars(query).all()
    return {"workspace_id": str(workspace.id), "user_role": getattr(user.role, "value", user.role), "count": len(leads), "leads": [{"id": str(lead.id), "name": lead.name, "phone": lead.phone, "workspace_id": str(lead.workspace_id), "assigned_to": str(lead.assigned_to) if lead.assigned_to else None} for lead in leads]}
