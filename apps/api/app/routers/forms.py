from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.workspace import Workspace

router = APIRouter(prefix="/forms", tags=["Lead Capture Forms"])


@router.get("/{workspace_key}")
def get_hosted_form_metadata(workspace_key: str, db: Annotated[Session, Depends(get_db)]):
    workspace = db.scalar(select(Workspace).where(Workspace.settings["webhook_key"].as_string() == workspace_key))
    if not workspace:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Form not found for this workspace key.")
    return {
        "agency_name": workspace.name,
        "city": workspace.settings.get("city", "Jaipur"),
        "webhook_url": f"/api/v1/webhooks/leads/{workspace_key}",
        "localities": ["Vaishali Nagar", "Mansarovar", "Jagatpura", "Malviya Nagar", "C-Scheme", "Ajmer Road", "Tonk Road", "Bani Park"],
        "embed_code": f'<iframe src="https://realgen.in/embed/form/{workspace_key}" width="100%" height="450" title="Property inquiry form"></iframe>',
    }
