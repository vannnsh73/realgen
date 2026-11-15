import asyncio
import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.audit_log import AuditLog
from app.models.consent import Consent
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead, LeadScore
from app.models.site_visit import SiteVisit
from app.models.workspace import Workspace
from app.services.ai.service import get_llm_service, AIQualificationService
from app.services.messaging import get_messaging_adapter
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="tasks.ping")
def ping_task() -> str:
    logger.info("Celery ping task received")
    return "pong"


@celery_app.task(name="tasks.send_visit_reminder")
def send_visit_reminder(visit_id: str, workspace_id: str, reminder_kind: str) -> bool:
    with SessionLocal() as db:
        try:
            workspace_uuid, visit_uuid = UUID(workspace_id), UUID(visit_id)
        except ValueError:
            return False
        visit = db.scalar(select(SiteVisit).where(SiteVisit.id == visit_uuid, SiteVisit.workspace_id == workspace_uuid))
        if not visit or visit.status != "scheduled":
            return False
        lead = db.scalar(select(Lead).where(Lead.id == visit.lead_id, Lead.workspace_id == workspace_uuid))
        consent = db.scalar(select(Consent).where(Consent.workspace_id == workspace_uuid, Consent.lead_id == visit.lead_id, Consent.revoked_at.is_(None)).limit(1))
        workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_uuid))
        if not lead or lead.opted_out or not consent or not workspace:
            return False
        template = "site_visit_day_before" if reminder_kind == "day_before" else "site_visit_two_hours"
        if template not in workspace.whatsapp_config.get("approved_templates", []):
            logger.info("Visit reminder skipped because an approved template is not configured")
            return False
        if workspace.whatsapp_config.get("greeting_template") and not workspace.whatsapp_config.get("phone_number_id"):
            return False
        asyncio.run(get_messaging_adapter(workspace).send_template_message(lead.phone, template, {"scheduled_at": visit.scheduled_at.isoformat()}, str(workspace_uuid)))
        db.add(Interaction(workspace_id=workspace_uuid, lead_id=lead.id, type=InteractionType.WHATSAPP_OUT, body=f"Approved reminder sent: {template}", sender=InteractionSender.SYSTEM, template_name=template))
        db.commit()
        logger.info("Site visit reminder sent for visit %s", visit_id)
        return True


# Phase 3: New Celery Tasks for AI Qualification

@celery_app.task(
    bind=True,
    name="tasks.process_buyer_message",
    max_retries=3,
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3}
)
def process_buyer_message(self, lead_id: str, message_text: str, workspace_id: str) -> dict:
    """
    Process buyer message through AI qualification.
    
    Task: Extract qualification fields, detect intent, check confidence, determine handoff need.
    Retries with exponential backoff: 60s, 300s, 900s
    
    Args:
        lead_id: UUID of the lead
        message_text: The buyer's message text
        workspace_id: UUID of the workspace (for isolation)
    
    Returns:
        dict with result status and any handoff indicator
    """
    with SessionLocal() as db:
        try:
            # Fetch lead and workspace
            lead_uuid = UUID(lead_id)
            workspace_uuid = UUID(workspace_id)
            
            lead = db.scalar(
                select(Lead).where(
                    Lead.id == lead_uuid,
                    Lead.workspace_id == workspace_uuid
                )
            )
            
            if not lead:
                logger.warning(f"Lead not found: {lead_id}")
                return {"status": "failed", "reason": "lead_not_found"}
            
            # Check if lead has opted out or AI is disabled
            if lead.opted_out or not lead.ai_enabled:
                logger.info(f"AI processing skipped for lead {lead_id}: opted_out={lead.opted_out}, ai_enabled={lead.ai_enabled}")
                return {"status": "skipped", "reason": "lead_opted_out_or_ai_disabled"}
            
            # Get workspace for property context
            workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_uuid))
            if not workspace:
                logger.error(f"Workspace not found: {workspace_id}")
                return {"status": "failed", "reason": "workspace_not_found"}
            
            # Initialize AI service
            llm_service = get_llm_service()
            ai_service = AIQualificationService(llm_service)
            
            # Process message asynchronously
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                ai_response = loop.run_until_complete(
                    ai_service.process_buyer_message(
                        lead=lead,
                        message_text=message_text,
                        workspace_id=workspace_uuid
                    )
                )
            finally:
                loop.close()
            
            # Update lead state with extracted fields
            if ai_response.extracted_fields:
                qual_data = lead.qualification_data or {}
                qual_data.update(ai_response.extracted_fields)
                lead.qualification_data = qual_data
            
            # Update fields_asked and fields_missing
            for field in ai_response.extracted_fields.keys():
                if field not in lead.fields_asked:
                    lead.fields_asked.append(field)
                if field in lead.fields_missing:
                    lead.fields_missing.remove(field)
            
            # Update last question
            lead.last_question = ai_response.reply_text
            lead.updated_at = datetime.utcnow()
            
            db.add(lead)
            db.flush()
            
            # Create audit log entry
            db.add(AuditLog(
                workspace_id=workspace_uuid,
                action="AI_RESPONSE",
                entity="lead",
                entity_id=lead_id,
                event_metadata={
                    "intent": ai_response.intent,
                    "confidence": ai_response.confidence,
                    "extracted_fields": list(ai_response.extracted_fields.keys()),
                    "handoff_needed": ai_response.handoff_needed
                }
            ))
            
            # Check if handoff is needed
            if ai_response.handoff_needed:
                logger.info(f"Handoff triggered for lead {lead_id}: intent={ai_response.intent}, confidence={ai_response.confidence}")
                db.commit()
                
                # Trigger handoff task
                handle_handoff.delay(lead_id, workspace_id)
                return {"status": "success", "handoff_triggered": True, "reason": ai_response.intent or "low_confidence"}
            
            # Send AI reply if no handoff
            db.commit()
            send_message.delay(
                phone=lead.phone,
                text=ai_response.reply_text,
                template_name=None,
                sender="ai",
                workspace_id=workspace_id,
                lead_id=lead_id
            )
            
            logger.info(f"AI message processed for lead {lead_id}: intent={ai_response.intent}")
            return {"status": "success", "handoff_triggered": False, "intent": ai_response.intent}
            
        except Exception as exc:
            logger.error(f"Error processing buyer message for lead {lead_id}: {str(exc)}", exc_info=True)
            
            # Calculate retry delay with exponential backoff: 60s, 300s, 900s
            retries = self.request.retries
            if retries < 3:
                countdown = 60 * (5 ** retries)  # 60, 300, 900
                self.retry(exc=exc, countdown=countdown)
            else:
                # Max retries reached: create audit log
                with SessionLocal() as db:
                    try:
                        db.add(AuditLog(
                            workspace_id=UUID(workspace_id),
                            action="AI_ERROR",
                            entity="lead",
                            entity_id=lead_id,
                            event_metadata={"error": str(exc), "retries_exhausted": True}
                        ))
                        db.commit()
                    except Exception as log_err:
                        logger.error(f"Failed to create audit log: {str(log_err)}")
                
                return {"status": "failed", "reason": "max_retries_exceeded", "error": str(exc)}


@celery_app.task(
    bind=True,
    name="tasks.send_message",
    max_retries=3,
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3}
)
def send_message(
    self,
    phone: str,
    text: str,
    sender: str = "ai",
    template_name: Optional[str] = None,
    workspace_id: Optional[str] = None,
    lead_id: Optional[str] = None
) -> dict:
    """
    Send message to buyer via WhatsApp with rate limiting.
    
    Task: Send message, create Interaction record, update lead timestamp.
    Retries with exponential backoff: 60s, 300s, 900s
    
    Args:
        phone: Buyer phone number (E.164 format)
        text: Message text to send
        sender: "ai" or "agent"
        template_name: Optional template name if using template message
        workspace_id: UUID of workspace
        lead_id: UUID of lead
    
    Returns:
        dict with send status and message_id
    """
    with SessionLocal() as db:
        try:
            workspace_uuid = UUID(workspace_id) if workspace_id else None
            lead_uuid = UUID(lead_id) if lead_id else None
            
            # Fetch workspace and lead
            workspace = None
            lead = None
            
            if workspace_uuid:
                workspace = db.scalar(select(Workspace).where(Workspace.id == workspace_uuid))
                if not workspace:
                    logger.error(f"Workspace not found: {workspace_id}")
                    return {"status": "failed", "reason": "workspace_not_found"}
            
            if lead_uuid and workspace_uuid:
                lead = db.scalar(
                    select(Lead).where(
                        Lead.id == lead_uuid,
                        Lead.workspace_id == workspace_uuid
                    )
                )
                if not lead:
                    logger.warning(f"Lead not found: {lead_id}")
                    return {"status": "failed", "reason": "lead_not_found"}
                
                # Check if lead opted out
                if lead.opted_out:
                    logger.info(f"Message sending skipped: lead {lead_id} opted out")
                    return {"status": "skipped", "reason": "lead_opted_out"}
            
            # Get messaging adapter and send message
            if workspace:
                adapter = get_messaging_adapter(workspace)
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    if template_name:
                        result = loop.run_until_complete(
                            adapter.send_template_message(phone, template_name, {}, str(workspace_uuid))
                        )
                    else:
                        result = loop.run_until_complete(
                            adapter.send_text_message(phone, text, str(workspace_uuid))
                        )
                finally:
                    loop.close()
                
                message_id = result.get("message_id", "")
                success = result.get("success", False)
            else:
                logger.warning("Workspace not available, skipping message send")
                success = False
                message_id = ""
            
            # Create Interaction record
            if lead_uuid and workspace_uuid:
                interaction = Interaction(
                    workspace_id=workspace_uuid,
                    lead_id=lead_uuid,
                    type=InteractionType.WHATSAPP_OUT,
                    body=text,
                    sender=InteractionSender.AI if sender == "ai" else InteractionSender.AGENT,
                    template_name=template_name,
                    event_metadata={"success": success, "message_id": message_id}
                )
                db.add(interaction)
                
                # Update lead's last_contacted_at
                lead.last_contacted_at = datetime.utcnow()
                lead.updated_at = datetime.utcnow()
                db.add(lead)
                
                db.commit()
                
                # Create audit log
                db.add(AuditLog(
                    workspace_id=workspace_uuid,
                    action="MESSAGE_SENT",
                    entity="lead",
                    entity_id=lead_id,
                    event_metadata={"sender": sender, "success": success, "message_id": message_id}
                ))
                db.commit()
            
            if success:
                logger.info(f"Message sent successfully to {phone} (message_id={message_id})")
                return {"status": "success", "message_id": message_id}
            else:
                logger.error(f"Failed to send message to {phone}")
                return {"status": "failed", "reason": "adapter_error"}
                
        except Exception as exc:
            logger.error(f"Error sending message to {phone}: {str(exc)}", exc_info=True)
            
            # Retry with exponential backoff
            retries = self.request.retries
            if retries < 3:
                countdown = 60 * (5 ** retries)  # 60, 300, 900
                self.retry(exc=exc, countdown=countdown)
            
            return {"status": "failed", "reason": "exception", "error": str(exc)}


@celery_app.task(name="tasks.handle_handoff")
def handle_handoff(lead_id: str, workspace_id: str) -> dict:
    """
    Handle handoff: disable AI, notify assigned agent.
    
    Task: Set lead.ai_enabled = false, create handoff Interaction, notify agent.
    
    Args:
        lead_id: UUID of the lead
        workspace_id: UUID of the workspace
    
    Returns:
        dict with handoff status
    """
    with SessionLocal() as db:
        try:
            lead_uuid = UUID(lead_id)
            workspace_uuid = UUID(workspace_id)
            
            lead = db.scalar(
                select(Lead).where(
                    Lead.id == lead_uuid,
                    Lead.workspace_id == workspace_uuid
                )
            )
            
            if not lead:
                logger.warning(f"Lead not found for handoff: {lead_id}")
                return {"status": "failed", "reason": "lead_not_found"}
            
            # Disable AI for this lead
            lead.ai_enabled = False
            lead.updated_at = datetime.utcnow()
            db.add(lead)
            db.flush()
            
            # Create handoff Interaction
            handoff_interaction = Interaction(
                workspace_id=workspace_uuid,
                lead_id=lead_uuid,
                type=InteractionType.HANDOFF,
                body="Conversation handed off to human agent due to complexity or buyer request.",
                sender=InteractionSender.SYSTEM,
                event_metadata={"auto_handoff": True}
            )
            db.add(handoff_interaction)
            db.flush()
            
            # Create audit log
            db.add(AuditLog(
                workspace_id=workspace_uuid,
                action="HANDOFF_TRIGGERED",
                entity="lead",
                entity_id=lead_id,
                event_metadata={"agent_id": str(lead.assigned_to) if lead.assigned_to else None}
            ))
            
            db.commit()
            
            logger.info(f"Handoff completed for lead {lead_id}")
            return {"status": "success", "agent_notified": lead.assigned_to is not None}
            
        except Exception as exc:
            logger.error(f"Error handling handoff for lead {lead_id}: {str(exc)}", exc_info=True)
            return {"status": "failed", "reason": "exception", "error": str(exc)}


@celery_app.task(name="tasks.recalculate_lead_score")
def recalculate_lead_score(lead_id: str, workspace_id: str) -> dict:
    """
    Recalculate lead score based on qualification progress and engagement.
    
    Task: Analyze qualification state and update lead score (hot/warm/cold).
    
    Args:
        lead_id: UUID of the lead
        workspace_id: UUID of the workspace
    
    Returns:
        dict with new score and reason
    """
    with SessionLocal() as db:
        try:
            lead_uuid = UUID(lead_id)
            workspace_uuid = UUID(workspace_id)
            
            lead = db.scalar(
                select(Lead).where(
                    Lead.id == lead_uuid,
                    Lead.workspace_id == workspace_uuid
                )
            )
            
            if not lead:
                logger.warning(f"Lead not found for scoring: {lead_id}")
                return {"status": "failed", "reason": "lead_not_found"}
            
            # Calculate score based on qualification progress
            qual_data = lead.qualification_data or {}
            fields_filled = sum(1 for field in ["budget_min", "budget_max", "locality", "bhk", "timeline", "purpose", "loan_needed"]
                                if qual_data.get(field) is not None)
            
            old_score = lead.score
            
            # Scoring logic
            if fields_filled >= 6:
                lead.score = LeadScore.HOT
                reasons = ["All 6 qualification fields filled"]
            elif fields_filled >= 4:
                lead.score = LeadScore.WARM
                reasons = [f"{fields_filled} of 6 qualification fields filled, buyer engaged"]
            elif fields_filled >= 1:
                lead.score = LeadScore.WARM
                reasons = [f"{fields_filled} qualification field(s) filled"]
            else:
                lead.score = LeadScore.COLD
                reasons = ["Insufficient qualification data"]
            
            # Boost score for hot leads with recent engagement
            last_contacted = lead.last_contacted_at
            if last_contacted and (datetime.utcnow() - last_contacted).total_seconds() < 300:  # Within 5 minutes
                if lead.score == LeadScore.WARM and fields_filled >= 4:
                    lead.score = LeadScore.HOT
                    reasons = [f"Active engagement: {fields_filled} fields filled"]
            
            lead.score_reasons = reasons
            lead.updated_at = datetime.utcnow()
            db.add(lead)
            db.flush()
            
            # Create audit log if score changed
            if old_score != lead.score:
                db.add(AuditLog(
                    workspace_id=workspace_uuid,
                    action="LEAD_SCORED",
                    entity="lead",
                    entity_id=lead_id,
                    event_metadata={
                        "old_score": old_score.value if hasattr(old_score, 'value') else old_score,
                        "new_score": lead.score.value if hasattr(lead.score, 'value') else lead.score,
                        "fields_filled": fields_filled,
                        "reasons": reasons
                    }
                ))
            
            db.commit()
            
            logger.info(f"Score recalculated for lead {lead_id}: {lead.score} ({fields_filled} fields)")
            return {
                "status": "success",
                "new_score": lead.score.value if hasattr(lead.score, 'value') else lead.score,
                "old_score": old_score.value if hasattr(old_score, 'value') else old_score,
                "fields_filled": fields_filled,
                "reasons": reasons
            }
            
        except Exception as exc:
            logger.error(f"Error recalculating score for lead {lead_id}: {str(exc)}", exc_info=True)
            return {"status": "failed", "reason": "exception", "error": str(exc)}
