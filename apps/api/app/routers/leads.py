import json
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_workspace, require_roles
from app.models.audit_log import AuditLog
from app.models.consent import Consent
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead, LeadScore, LeadStatus
from app.models.site_visit import SiteVisit
from app.models.task import Task
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.schemas.lead import (
    InteractionCreate,
    InteractionOut,
    LeadAssign,
    LeadCreate,
    LeadOut,
    LeadPipelineStats,
    LeadStageStat,
    LeadUpdate,
)
from app.services.lead_service import LeadService

router = APIRouter(prefix="/leads", tags=["Leads Management"])


def lead_output(db: Session, lead: Lead) -> LeadOut:
    assigned_name = None
    if lead.assigned_to:
        user = db.scalar(select(User).where(User.id == lead.assigned_to, User.workspace_id == lead.workspace_id))
        assigned_name = user.name if user else None
    return LeadOut(
        id=str(lead.id), workspace_id=str(lead.workspace_id), name=lead.name, phone=lead.phone,
        email=lead.email, source=lead.source, campaign=lead.campaign, utm=lead.utm,
        status=lead.status, score=lead.score, score_reasons=lead.score_reasons,
        ai_summary=lead.ai_summary, lost_reason=lead.lost_reason, qualification=lead.qualification,
        # Phase 3: Include new fields
        qualification_data=lead.qualification_data or {},
        fields_asked=lead.fields_asked or [],
        fields_missing=lead.fields_missing or [],
        last_question=lead.last_question,
        matched_properties=lead.matched_properties or [],
        assigned_to=str(lead.assigned_to) if lead.assigned_to else None,
        assigned_user_name=assigned_name, tags=lead.tags, ai_enabled=lead.ai_enabled,
        opted_out=lead.opted_out, last_contacted_at=lead.last_contacted_at,
        created_at=lead.created_at, updated_at=lead.updated_at,
    )


def interaction_output(item: Interaction) -> InteractionOut:
    return InteractionOut(
        id=str(item.id), lead_id=str(item.lead_id), workspace_id=str(item.workspace_id),
        type=item.type, body=item.body, sender=item.sender,
        metadata=item.event_metadata or {}, 
        template_name=item.template_name, 
        whatsapp_message_id=item.whatsapp_message_id,  # Phase 3
        created_at=item.created_at,
    )


@router.get("", response_model=list[LeadOut])
def list_leads(
    current_user: Annotated[User, Depends(get_current_user)],
    current_workspace: Annotated[Workspace, Depends(get_current_workspace)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[LeadStatus | None, Query(alias="status")] = None,
    locality: str | None = None, score: LeadScore | None = None,
    source: str | None = None, search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100, skip: Annotated[int, Query(ge=0)] = 0,
):
    query = select(Lead).where(Lead.workspace_id == current_workspace.id)
    if current_user.role == UserRole.AGENT:
        query = query.where(Lead.assigned_to == current_user.id)
    if status_filter:
        query = query.where(Lead.status == status_filter)
    if score:
        query = query.where(Lead.score == score)
    if source:
        query = query.where(Lead.source == source)
    if locality:
        query = query.where(func.lower(Lead.qualification["locality"].as_string()).contains(locality.lower()))
    if search:
        needle = f"%{search.strip().lower()}%"
        query = query.where((func.lower(Lead.name).like(needle)) | (Lead.phone.like(f"%{search.strip()}%")))
    leads = db.scalars(query.order_by(Lead.created_at.desc()).offset(skip).limit(limit)).all()
    return [lead_output(db, item) for item in leads]


@router.get("/stats", response_model=LeadPipelineStats)
def pipeline_stats(
    user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)],
    db: Annotated[Session, Depends(get_db)],
):
    query = select(Lead).where(Lead.workspace_id == ws.id)
    if user.role == UserRole.AGENT:
        query = query.where(Lead.assigned_to == user.id)
    leads = db.scalars(query).all()
    stages = []
    for stage in LeadStatus:
        stage_leads = [item for item in leads if item.status == stage]
        total = sum(float((item.qualification or {}).get("budget_max") or 0) for item in stage_leads)
        stages.append(LeadStageStat(status=stage, count=len(stage_leads), total_budget=total))
    return LeadPipelineStats(
        total_leads=len(leads), total_pipeline_value=sum(stage.total_budget for stage in stages),
        stages=stages, hot_leads_count=sum(item.score == LeadScore.HOT for item in leads),
    )


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(
    data: LeadCreate, user: Annotated[User, Depends(get_current_user)],
    ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)],
):
    assigned_to = UUID(data.assigned_to) if data.assigned_to else None
    if assigned_to:
        member = db.scalar(select(User).where(User.id == assigned_to, User.workspace_id == ws.id, User.active.is_(True)))
        if not member:
            raise HTTPException(status_code=422, detail="Assignee must be an active workspace member")
        if user.role == UserRole.AGENT and assigned_to != user.id:
            raise HTTPException(status_code=403, detail="Agents can only assign leads to themselves")
    lead, _created = LeadService.create_or_merge_lead(
        db, ws.id, name=data.name, phone=data.phone, email=data.email,
        source=data.source or "manual", campaign=data.campaign, utm=data.utm,
        qualification=data.qualification, 
        # Phase 3: Pass new fields
        qualification_data=data.qualification_data,
        fields_asked=data.fields_asked,
        fields_missing=data.fields_missing,
        last_question=data.last_question,
        matched_properties=data.matched_properties,
        tags=data.tags, status=data.status, assigned_to=assigned_to,
    )
    return lead_output(db, lead)


def accessible_lead(db: Session, lead_id: str, ws: Workspace, user: User) -> Lead:
    try:
        parsed_id = UUID(lead_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Lead not found") from exc
    lead = db.scalar(select(Lead).where(Lead.id == parsed_id, Lead.workspace_id == ws.id))
    if not lead or (user.role == UserRole.AGENT and lead.assigned_to != user.id):
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    db.add(AuditLog(workspace_id=ws.id, user_id=user.id, action="view", entity="lead", entity_id=str(lead.id)))
    db.commit()
    return lead_output(db, lead)


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: str, data: LeadUpdate, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    changes = data.model_dump(exclude_unset=True)
    if "assigned_to" in changes and changes["assigned_to"]:
        assignee_id = UUID(changes["assigned_to"])
        member = db.scalar(select(User).where(User.id == assignee_id, User.workspace_id == ws.id, User.active.is_(True)))
        if not member:
            raise HTTPException(status_code=422, detail="Assignee must be an active workspace member")
        changes["assigned_to"] = assignee_id
    old_status = lead.status
    for key, value in changes.items():
        if value is not None or key in {"email", "assigned_to", "lost_reason"}:
            setattr(lead, key, value)
    if lead.status != old_status:
        old_value = getattr(old_status, "value", old_status)
        new_value = getattr(lead.status, "value", lead.status)
        db.add(Interaction(workspace_id=ws.id, lead_id=lead.id, type=InteractionType.STATUS_CHANGE, body=f"Status changed from {old_value} to {new_value}", sender=InteractionSender.AGENT, event_metadata={"from": old_value, "to": new_value, "user_id": str(user.id)}))
    lead.score, lead.score_reasons = LeadService.calculate_score(lead.qualification, lead.status, lead.source)
    lead.updated_at = datetime.now(UTC)
    db.add(AuditLog(workspace_id=ws.id, user_id=user.id, action="edit", entity="lead", entity_id=str(lead.id)))
    db.commit()
    db.refresh(lead)
    return lead_output(db, lead)


@router.patch("/{lead_id}/assign", response_model=LeadOut)
def assign_lead(lead_id: str, data: LeadAssign, user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    assignee_id = UUID(data.assigned_to)
    if not db.scalar(select(User).where(User.id == assignee_id, User.workspace_id == ws.id, User.active.is_(True))):
        raise HTTPException(status_code=422, detail="Assignee must be an active workspace member")
    lead.assigned_to = assignee_id
    db.commit()
    db.refresh(lead)
    return lead_output(db, lead)


@router.post("/import")
async def import_leads_csv(user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)], file: Annotated[UploadFile, File()]):
    from app.services.csv_service import CSVService
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be a valid .csv file")
    content = (await file.read()).decode("utf-8-sig", errors="replace")
    return CSVService.import_csv(db, ws.id, content)


@router.get("/{lead_id}/export")
def export_lead(
    lead_id: str,
    user: Annotated[User, Depends(get_current_user)],
    ws: Annotated[Workspace, Depends(get_current_workspace)],
    db: Annotated[Session, Depends(get_db)],
):
    lead = accessible_lead(db, lead_id, ws, user)
    interactions = db.scalars(
        select(Interaction)
        .where(Interaction.workspace_id == ws.id, Interaction.lead_id == lead.id)
        .order_by(Interaction.created_at)
    ).all()
    consents = db.scalars(
        select(Consent).where(Consent.workspace_id == ws.id, Consent.lead_id == lead.id)
    ).all()
    visits = db.scalars(
        select(SiteVisit).where(SiteVisit.workspace_id == ws.id, SiteVisit.lead_id == lead.id)
    ).all()
    tasks = db.scalars(
        select(Task).where(Task.workspace_id == ws.id, Task.lead_id == lead.id)
    ).all()
    payload = {
        "lead": lead_output(db, lead).model_dump(mode="json"),
        "interactions": [interaction_output(item).model_dump(mode="json") for item in interactions],
        "consents": [
            {
                "channel": item.channel,
                "granted_at": item.granted_at.isoformat(),
                "wording": item.wording,
                "source": item.source,
                "revoked_at": item.revoked_at.isoformat() if item.revoked_at else None,
            }
            for item in consents
        ],
        "site_visits": [
            {
                "id": str(item.id),
                "property_id": str(item.property_id),
                "agent_id": str(item.agent_id) if item.agent_id else None,
                "scheduled_at": item.scheduled_at.isoformat(),
                "status": item.status,
                "feedback": item.feedback,
            }
            for item in visits
        ],
        "tasks": [
            {
                "id": str(item.id),
                "title": item.title,
                "due_at": item.due_at.isoformat(),
                "done": item.done,
            }
            for item in tasks
        ],
    }
    return Response(
        content=json.dumps(payload, ensure_ascii=False),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="lead-{lead.id}.json"'},
    )


@router.get("/{lead_id}/interactions", response_model=list[InteractionOut])
def timeline(lead_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    items = db.scalars(select(Interaction).where(Interaction.workspace_id == ws.id, Interaction.lead_id == lead.id).order_by(Interaction.created_at)).all()
    return [interaction_output(item) for item in items]


@router.post("/{lead_id}/interactions", response_model=InteractionOut, status_code=201)
def add_interaction(lead_id: str, data: InteractionCreate, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    # Phase 3: Support new interaction fields (whatsapp_message_id, template_name)
    item = Interaction(
        workspace_id=ws.id, 
        lead_id=lead.id, 
        type=data.type, 
        body=data.body, 
        sender=data.sender, 
        event_metadata=data.metadata,
        template_name=data.template_name,
        whatsapp_message_id=data.whatsapp_message_id
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return interaction_output(item)


@router.delete("/{lead_id}", status_code=204)
def delete_lead(lead_id: str, user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = accessible_lead(db, lead_id, ws, user)
    for model in (Interaction, Consent, Task, SiteVisit):
        records = db.scalars(select(model).where(model.workspace_id == ws.id, model.lead_id == lead.id)).all()
        for item in records:
            db.delete(item)
    db.add(AuditLog(workspace_id=ws.id, user_id=user.id, action="delete", entity="lead", entity_id=str(lead.id)))
    db.delete(lead)
    db.commit()


@router.post("/{lead_id}/merge", response_model=LeadOut)
def merge_leads(lead_id: str, merge_data: dict, user: Annotated[User, Depends(require_roles([UserRole.OWNER, UserRole.ADMIN]))], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    secondary_id = merge_data.get("secondary_lead_id")
    if not secondary_id:
        raise HTTPException(status_code=400, detail="secondary_lead_id is required")
    primary = accessible_lead(db, lead_id, ws, user)
    secondary = accessible_lead(db, str(secondary_id), ws, user)
    if primary.id == secondary.id:
        raise HTTPException(status_code=400, detail="Choose two different leads")
    if not primary.email:
        primary.email = secondary.email
    primary.tags = list(set(primary.tags or []) | set(secondary.tags or []))
    primary.qualification = {**(secondary.qualification or {}), **(primary.qualification or {})}
    primary.score, primary.score_reasons = LeadService.calculate_score(primary.qualification, primary.status, primary.source)
    interactions = db.scalars(select(Interaction).where(Interaction.workspace_id == ws.id, Interaction.lead_id == secondary.id)).all()
    for item in interactions:
        item.lead_id = primary.id
    for model in (Consent, Task, SiteVisit):
        records = db.scalars(select(model).where(model.workspace_id == ws.id, model.lead_id == secondary.id)).all()
        for item in records:
            item.lead_id = primary.id
    db.add(Interaction(workspace_id=ws.id, lead_id=primary.id, type=InteractionType.MERGE, body="A duplicate lead record was merged.", sender=InteractionSender.SYSTEM, event_metadata={"merged_secondary_id": str(secondary.id), "merged_by": str(user.id)}))
    db.add(AuditLog(workspace_id=ws.id, user_id=user.id, action="merge", entity="lead", entity_id=str(primary.id)))
    db.delete(secondary)
    db.commit()
    db.refresh(primary)
    return lead_output(db, primary)
