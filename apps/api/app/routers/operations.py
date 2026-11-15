import asyncio
import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_current_workspace
from app.models.consent import Consent
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead, LeadStatus
from app.models.property import Property
from app.models.site_visit import SiteVisit
from app.models.task import Task
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.schemas.operations import (
    ConsentInput,
    MessageSendRequest,
    MessageSendResponse,
    MessageSender,
    MessageType,
    PropertyInput,
    TaskInput,
    TaskUpdate,
    VisitInput,
    VisitUpdate,
)
from app.services.messaging import get_messaging_adapter

router = APIRouter(tags=["Workspace operations"])
logger = logging.getLogger(__name__)


def parse_id(raw: str) -> UUID:
    try:
        return UUID(raw)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Record not found") from exc


def owned_lead(db: Session, lead_id: str, workspace: Workspace, user: User) -> Lead:
    lead = db.scalar(select(Lead).where(Lead.id == parse_id(lead_id), Lead.workspace_id == workspace.id))
    if not lead or (user.role == UserRole.AGENT and lead.assigned_to != user.id):
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.get("/dashboard/today")
def today(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    now = datetime.now(UTC)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    leads_q = select(Lead).where(Lead.workspace_id == ws.id)
    tasks_q = select(Task).where(Task.workspace_id == ws.id, Task.done.is_(False))
    visits_q = select(SiteVisit).where(SiteVisit.workspace_id == ws.id, SiteVisit.scheduled_at >= start, SiteVisit.scheduled_at < end)
    if user.role == UserRole.AGENT:
        leads_q = leads_q.where(Lead.assigned_to == user.id)
        tasks_q = tasks_q.where(Task.assignee == user.id)
        visits_q = visits_q.where(SiteVisit.agent_id == user.id)
    leads, tasks, visits = db.scalars(leads_q).all(), db.scalars(tasks_q).all(), db.scalars(visits_q).all()
    return {"new_leads": sum(item.created_at >= start for item in leads), "unanswered_leads": sum(getattr(item.status, "value", item.status) == LeadStatus.NEW.value for item in leads), "visits_today": len(visits), "overdue_tasks": sum(item.due_at < now for item in tasks)}


@router.get("/reports")
def reports(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    query = select(Lead).where(Lead.workspace_id == ws.id)
    if user.role == UserRole.AGENT:
        query = query.where(Lead.assigned_to == user.id)
    leads = db.scalars(query).all()
    sources: dict[str, int] = {}
    funnel: dict[str, int] = {}
    activity: dict[UUID, int] = {}
    response_times: list[float] = []
    for lead in leads:
        sources[lead.source] = sources.get(lead.source, 0) + 1
        stage = getattr(lead.status, "value", lead.status)
        funnel[stage] = funnel.get(stage, 0) + 1
        if lead.assigned_to:
            activity[lead.assigned_to] = activity.get(lead.assigned_to, 0) + 1
        first_reply = db.scalar(select(Interaction).where(Interaction.workspace_id == ws.id, Interaction.lead_id == lead.id, Interaction.type == InteractionType.WHATSAPP_OUT).order_by(Interaction.created_at).limit(1))
        if first_reply:
            response_times.append(max(0.0, (first_reply.created_at - lead.created_at).total_seconds()))
    members = db.scalars(select(User).where(User.workspace_id == ws.id, User.active.is_(True))).all()
    names = {member.id: member.name for member in members}
    return {"total_leads": len(leads), "sources": sources, "funnel": funnel, "average_response_time_seconds": sum(response_times) / len(response_times) if response_times else None, "agent_activity": [{"agent_id": str(agent_id), "name": names.get(agent_id, "Former teammate"), "leads": count} for agent_id, count in activity.items()]}


@router.get("/properties")
def list_properties(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    return db.scalars(select(Property).where(Property.workspace_id == ws.id).order_by(Property.created_at.desc())).all()


@router.post("/properties", status_code=201)
def create_property(data: PropertyInput, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    item = Property(workspace_id=ws.id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/properties/{item_id}")
def update_property(item_id: str, data: PropertyInput, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    item = db.scalar(select(Property).where(Property.id == parse_id(item_id), Property.workspace_id == ws.id))
    if not item:
        raise HTTPException(status_code=404, detail="Property not found")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/properties/{item_id}", status_code=204)
def delete_property(item_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    item = db.scalar(select(Property).where(Property.id == parse_id(item_id), Property.workspace_id == ws.id))
    if not item:
        raise HTTPException(status_code=404, detail="Property not found")
    db.delete(item)
    db.commit()


@router.get("/leads/{lead_id}/properties/matches")
def matching_properties(lead_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, lead_id, ws, user)
    q = lead.qualification or {}
    properties = db.scalars(select(Property).where(Property.workspace_id == ws.id, Property.status == "available")).all()
    return [p for p in properties if (not q.get("locality") or q["locality"].lower() in p.locality.lower()) and (not q.get("bhk") or p.bhk == int(q["bhk"])) and (not q.get("budget_min") or p.price >= float(q["budget_min"])) and (not q.get("budget_max") or p.price <= float(q["budget_max"]))]


@router.get("/visits")
def list_visits(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    query = select(SiteVisit).where(SiteVisit.workspace_id == ws.id)
    if user.role == UserRole.AGENT:
        query = query.where(SiteVisit.agent_id == user.id)
    return db.scalars(query.order_by(SiteVisit.scheduled_at)).all()


@router.post("/visits", status_code=201)
def create_visit(data: VisitInput, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, data.lead_id, ws, user)
    property_item = db.scalar(select(Property).where(Property.id == parse_id(data.property_id), Property.workspace_id == ws.id, Property.status == "available"))
    if not property_item:
        raise HTTPException(status_code=400, detail="Available property not found")
    if user.role == UserRole.AGENT and data.agent_id and parse_id(data.agent_id) != user.id:
        raise HTTPException(status_code=403, detail="Agents can only schedule visits assigned to themselves")
    agent_id = parse_id(data.agent_id) if data.agent_id else lead.assigned_to
    if agent_id and not db.scalar(select(User).where(User.id == agent_id, User.workspace_id == ws.id, User.active.is_(True))):
        raise HTTPException(status_code=422, detail="Agent must be an active workspace member")
    visit = SiteVisit(workspace_id=ws.id, lead_id=lead.id, property_id=property_item.id, agent_id=agent_id, scheduled_at=data.scheduled_at)
    db.add(visit)
    db.add(Task(workspace_id=ws.id, lead_id=lead.id, assignee=agent_id, due_at=data.scheduled_at, title=f"Site visit: {property_item.title}"))
    db.flush()
    lead.status = LeadStatus.SITE_VISIT
    db.add(Interaction(workspace_id=ws.id, lead_id=lead.id, type=InteractionType.NOTE, body=f"Site visit booked for {property_item.title} on {data.scheduled_at.isoformat()}.", sender=InteractionSender.SYSTEM))
    db.commit()
    db.refresh(visit)
    from app.workers.tasks import send_visit_reminder

    consent = db.scalar(
        select(Consent).where(
            Consent.workspace_id == ws.id,
            Consent.lead_id == lead.id,
            Consent.revoked_at.is_(None),
        ).limit(1)
    )
    if consent and not lead.opted_out:
        reminder_jobs = []
        for reminder_kind, run_at in (
            ("day_before", data.scheduled_at - timedelta(days=1)),
            ("two_hours", data.scheduled_at - timedelta(hours=2)),
        ):
            if run_at > datetime.now(UTC):
                reminder_jobs.append((reminder_kind, run_at))
        try:
            for reminder_kind, run_at in reminder_jobs:
                send_visit_reminder.apply_async(
                    args=[str(visit.id), str(ws.id), reminder_kind],
                    eta=run_at,
                )
        except Exception:
            logger.exception("Could not queue visit reminder jobs")
    return visit


@router.patch("/visits/{visit_id}")
def update_visit(visit_id: str, data: VisitUpdate, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    visit = db.scalar(select(SiteVisit).where(SiteVisit.id == parse_id(visit_id), SiteVisit.workspace_id == ws.id))
    if not visit or (user.role == UserRole.AGENT and visit.agent_id != user.id):
        raise HTTPException(status_code=404, detail="Site visit not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(visit, key, value)
    if visit.status in {"done", "no_show"}:
        title = "Post-visit follow-up" if visit.status == "done" else "Follow up after missed site visit"
        db.add(Task(workspace_id=ws.id, lead_id=visit.lead_id, assignee=visit.agent_id, due_at=datetime.now(UTC), title=title))
    db.commit()
    db.refresh(visit)
    return visit


@router.get("/tasks")
def list_tasks(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    query = select(Task).where(Task.workspace_id == ws.id)
    if user.role == UserRole.AGENT:
        query = query.where((Task.assignee == user.id) | (Task.assignee.is_(None)))
    return db.scalars(query.order_by(Task.due_at)).all()


@router.post("/tasks", status_code=201)
def create_task(data: TaskInput, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, data.lead_id, ws, user)
    assignee = parse_id(data.assignee) if data.assignee else lead.assigned_to
    if assignee and not db.scalar(select(User).where(User.id == assignee, User.workspace_id == ws.id, User.active.is_(True))):
        raise HTTPException(status_code=422, detail="Assignee must be an active workspace member")
    task = Task(workspace_id=ws.id, lead_id=lead.id, title=data.title, due_at=data.due_at, assignee=assignee)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task
    return task


@router.patch("/tasks/{task_id}")
def update_task(task_id: str, data: TaskUpdate, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    task = db.scalar(select(Task).where(Task.id == parse_id(task_id), Task.workspace_id == ws.id))
    if not task or (user.role == UserRole.AGENT and task.assignee not in (None, user.id)):
        raise HTTPException(status_code=404, detail="Task not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


@router.post("/leads/{lead_id}/consents", status_code=201)
def record_consent(lead_id: str, data: ConsentInput, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, lead_id, ws, user)
    consent = Consent(workspace_id=ws.id, lead_id=lead.id, wording=data.wording, source=data.source)
    db.add(consent)
    lead.opted_out = False
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/leads/{lead_id}/consents")
def list_consents(lead_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, lead_id, ws, user)
    return db.scalars(select(Consent).where(Consent.workspace_id == ws.id, Consent.lead_id == lead.id).order_by(Consent.granted_at.desc())).all()


@router.post("/leads/{lead_id}/opt-out", status_code=204)
def revoke_consent(lead_id: str, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, lead_id, ws, user)
    lead.opted_out = True
    lead.ai_enabled = False
    for consent in db.scalars(select(Consent).where(Consent.workspace_id == ws.id, Consent.lead_id == lead.id, Consent.revoked_at.is_(None))).all():
        consent.revoked_at = datetime.now(UTC)
    db.commit()


@router.get("/inbox")
def inbox(user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    query = select(Lead).where(Lead.workspace_id == ws.id)
    if user.role == UserRole.AGENT:
        query = query.where(Lead.assigned_to == user.id)
    leads = db.scalars(query.order_by(Lead.last_contacted_at.desc().nullslast())).all()
    return [{"lead": lead, "messages": db.scalars(select(Interaction).where(Interaction.workspace_id == ws.id, Interaction.lead_id == lead.id, Interaction.type.in_([InteractionType.WHATSAPP_IN, InteractionType.WHATSAPP_OUT])).order_by(Interaction.created_at)).all()} for lead in leads]


@router.post("/inbox/{lead_id}/reply", status_code=201)
def reply_inbox(lead_id: str, body: dict, user: Annotated[User, Depends(get_current_user)], ws: Annotated[Workspace, Depends(get_current_workspace)], db: Annotated[Session, Depends(get_db)]):
    lead = owned_lead(db, lead_id, ws, user)
    if lead.opted_out:
        raise HTTPException(status_code=409, detail="Lead has opted out")
    consent = db.scalar(select(Consent).where(Consent.workspace_id == ws.id, Consent.lead_id == lead.id, Consent.revoked_at.is_(None)).limit(1))
    if not consent:
        raise HTTPException(status_code=409, detail="Record WhatsApp consent before sending")
    if settings.MESSAGING_PROVIDER.lower() == "whatsapp_cloud" and not ws.whatsapp_config.get("phone_number_id"):
        raise HTTPException(status_code=503, detail="Configure the workspace WhatsApp phone number before sending")
    if user.role == UserRole.AGENT and lead.assigned_to != user.id:
        raise HTTPException(status_code=404, detail="Lead not found")
    message = str(body.get("message", "")).strip()
    template_name = str(body.get("template_name", "")).strip()
    if len(message) > 4096 or (not message and not template_name):
        raise HTTPException(status_code=422, detail="Enter a reply or choose an approved template")
    adapter = get_messaging_adapter(ws)
    if template_name:
        if template_name not in ws.whatsapp_config.get("approved_templates", []):
            raise HTTPException(status_code=422, detail="Choose a workspace-approved WhatsApp template")
        asyncio.run(adapter.send_template_message(lead.phone, template_name, {"body": message} if message else None, str(ws.id)))
        logged_body = f"Approved template sent: {template_name}" + (f" · {message}" if message else "")
    else:
        latest_inbound = db.scalar(select(Interaction).where(Interaction.workspace_id == ws.id, Interaction.lead_id == lead.id, Interaction.type == InteractionType.WHATSAPP_IN).order_by(Interaction.created_at.desc()).limit(1))
        if not latest_inbound or (datetime.now(UTC) - latest_inbound.created_at.replace(tzinfo=UTC)).total_seconds() > 86400:
            raise HTTPException(status_code=409, detail="Free-form replies require a buyer message within 24 hours; choose an approved template")
        asyncio.run(adapter.send_text_message(lead.phone, message, str(ws.id)))
        logged_body = message
    interaction = Interaction(workspace_id=ws.id, lead_id=lead.id, type=InteractionType.WHATSAPP_OUT, body=logged_body, sender=InteractionSender.AGENT, template_name=template_name or None)
    lead.last_contacted_at = datetime.now(UTC)
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


@router.post("/messages/send", status_code=201)
async def send_message(
    request: MessageSendRequest,
    user: Annotated[User, Depends(get_current_user)],
    ws: Annotated[Workspace, Depends(get_current_workspace)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageSendResponse:
    """
    Send an outbound WhatsApp message to a lead.
    
    Supports both AI-generated and agent-typed messages.
    Validates lead exists, workspace is configured, and lead not opted out.
    Creates Interaction record and updates last_contacted_at.
    Implements idempotency for AI messages (60-second window).
    
    Args:
        request: MessageSendRequest with lead_id, message_text, message_type, sender
        user: Current authenticated user
        ws: Current workspace
        db: Database session
    
    Returns:
        MessageSendResponse with success status, message_id, timestamp, or error
    """
    # Validation: lead exists and is in this workspace
    lead = owned_lead(db, request.lead_id, ws, user)
    
    # Validation: lead not opted out
    if lead.opted_out:
        error_msg = "Lead has opted out of messaging"
        logger.warning(f"Attempted to send message to opted-out lead {lead.id} in workspace {ws.id}")
        return MessageSendResponse(success=False, error=error_msg)
    
    # Validation: workspace has WhatsApp config
    whatsapp_config = ws.get_whatsapp_config() if hasattr(ws, 'get_whatsapp_config') else None
    if not whatsapp_config and not ws.whatsapp_config:
        error_msg = "Workspace WhatsApp configuration not found"
        logger.error(f"WhatsApp config missing for workspace {ws.id}")
        return MessageSendResponse(success=False, error=error_msg)
    
    # Validation: message text not empty and within limits
    message_text = request.message_text.strip()
    if not message_text or len(message_text) > 4096:
        return MessageSendResponse(
            success=False,
            error="Message text must be between 1 and 4096 characters"
        )
    
    # Idempotency check for AI messages: don't send duplicate within 60 seconds
    if request.sender == MessageSender.AI:
        recent_ai_message = db.scalar(
            select(Interaction).where(
                Interaction.workspace_id == ws.id,
                Interaction.lead_id == lead.id,
                Interaction.type == InteractionType.WHATSAPP_OUT,
                Interaction.sender == InteractionSender.AI,
                Interaction.body == message_text,
                Interaction.created_at >= datetime.now(UTC) - timedelta(seconds=60),
            ).order_by(Interaction.created_at.desc()).limit(1)
        )
        if recent_ai_message:
            logger.info(f"Idempotency check: skipping duplicate AI message for lead {lead.id}")
            return MessageSendResponse(
                success=False,
                error="Duplicate message detected within 60 seconds. Message not sent."
            )
    
    # Send message via WhatsApp adapter
    try:
        adapter = get_messaging_adapter(ws)
        
        if request.message_type == MessageType.TEMPLATE:
            result = await adapter.send_template_message(
                to_phone=lead.phone,
                template_name=request.message_text,  # For templates, message_text is template name
                parameters=None,
                workspace_id=str(ws.id)
            )
        else:  # FREE_FORM
            result = await adapter.send_text_message(
                to_phone=lead.phone,
                message=message_text,
                workspace_id=str(ws.id)
            )
        
        message_id = result.get("message_id") or result.get("id")
        
        # On success: create Interaction record
        interaction = Interaction(
            workspace_id=ws.id,
            lead_id=lead.id,
            type=InteractionType.WHATSAPP_OUT,
            body=message_text,
            sender=InteractionSender.AI if request.sender == MessageSender.AI else InteractionSender.AGENT,
            template_name=request.message_text if request.message_type == MessageType.TEMPLATE else None,
            whatsapp_message_id=message_id,
        )
        db.add(interaction)
        
        # Update lead.last_contacted_at
        lead.last_contacted_at = datetime.now(UTC)
        db.add(lead)
        db.commit()
        
        logger.info(
            f"Message sent successfully: lead={lead.id}, workspace={ws.id}, "
            f"message_id={message_id}, sender={request.sender}"
        )
        
        return MessageSendResponse(
            success=True,
            message_id=message_id,
            timestamp=datetime.now(UTC)
        )
    
    except Exception as e:
        logger.error(
            f"Failed to send message: lead={lead.id}, workspace={ws.id}, "
            f"sender={request.sender}, error={str(e)}"
        )
        
        # On failure: create Interaction with error details
        error_details = str(e)
        interaction = Interaction(
            workspace_id=ws.id,
            lead_id=lead.id,
            type=InteractionType.WHATSAPP_OUT,
            body=f"[FAILED] {message_text}",
            sender=InteractionSender.AI if request.sender == MessageSender.AI else InteractionSender.AGENT,
            template_name=request.message_text if request.message_type == MessageType.TEMPLATE else None,
            event_metadata={
                "error": error_details,
                "status": "failed",
            }
        )
        db.add(interaction)
        db.commit()
        
        return MessageSendResponse(
            success=False,
            error=f"Failed to send message via WhatsApp adapter: {error_details}"
        )
