import hashlib
import hmac
import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.consent import Consent
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead
from app.models.workspace import Workspace
from app.schemas.lead import WebhookLeadIn
from app.services.lead_service import LeadService
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.get("/whatsapp")
async def verify_whatsapp_webhook(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Webhook verification failed")


@router.post("/whatsapp")
async def receive_whatsapp_webhook(request: Request, db: Annotated[Session, Depends(get_db)]):
    """
    Phase 3 Task 3: WhatsApp Webhook Ingestion Endpoint
    
    Receives inbound messages from Meta Cloud API.
    
    Workflow:
    1. Read request body as bytes
    2. Verify X-Hub-Signature-256 header using workspace webhook_key
    3. Parse JSON: extract sender phone, message text, message_id
    4. Find workspace by phone_number_id
    5. Normalize phone to E.164 format
    6. Look up lead by (workspace_id, normalized_phone)
    7. If lead not found: return 200 OK silently
    8. Check Interaction.whatsapp_message_id for idempotency
    9. If duplicate: return 200 OK silently
    10. Create Interaction(type="whatsapp_in", body=text, whatsapp_message_id)
    11. Check for opt-out keywords and handle
    12. Return 200 OK immediately
    """
    # Step 1: Read request body as bytes
    raw = await request.body()
    
    # Step 2: Verify X-Hub-Signature-256 header
    signature = request.headers.get("x-hub-signature-256", "")
    if not signature:
        raise HTTPException(
            status_code=400,
            detail="Missing X-Hub-Signature-256 header"
        )
    
    # Find workspace and verify signature
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail="Malformed JSON in request body"
        ) from exc
    
    # Extract phone_number_id to find workspace
    phone_number_id = None
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_number_id = value.get("metadata", {}).get("phone_number_id")
            if phone_number_id:
                break
    
    # Step 4: Find workspace by phone_number_id
    workspaces = db.scalars(select(Workspace)).all()
    workspace = None
    for ws in workspaces:
        if ws.whatsapp_config and ws.whatsapp_config.get("phone_number_id") == phone_number_id:
            workspace = ws
            break
    
    if not workspace:
        # No matching workspace - return 200 OK (silent failure)
        return {"status": "ok", "processed": 0}
    
    # Step 2b: Verify signature using workspace webhook_key
    webhook_key = workspace.whatsapp_config.get("webhook_key", "")
    if not webhook_key:
        raise HTTPException(
            status_code=403,
            detail="Invalid signature: workspace not properly configured"
        )
    
    expected_signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        raw,
        hashlib.sha256
    ).hexdigest()
    
    if not hmac.compare_digest(signature, expected_signature):
        # Log security event
        raise HTTPException(
            status_code=403,
            detail="Invalid signature: verification failed"
        )
    
    # Step 3-11: Process messages
    processed = 0
    
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            
            for message in value.get("messages", []):
                # Step 3: Extract message fields
                sender_phone_raw = message.get("from", "")
                message_text = message.get("text", {}).get("body", "").strip()
                message_id = message.get("id", "")
                
                # Step 5: Normalize phone to E.164 format
                sender_phone = LeadService.normalize_phone(sender_phone_raw)
                
                # Step 6: Look up lead by (workspace_id, normalized_phone)
                lead = db.scalar(
                    select(Lead).where(
                        Lead.workspace_id == workspace.id,
                        Lead.phone == sender_phone
                    )
                )
                
                # Step 7: If lead not found, skip silently
                if not lead:
                    continue
                
                # Step 8: Check idempotency via whatsapp_message_id
                if message_id:
                    existing_interaction = db.scalar(
                        select(Interaction).where(
                            Interaction.workspace_id == workspace.id,
                            Interaction.lead_id == lead.id,
                            Interaction.whatsapp_message_id == message_id
                        )
                    )
                    
                    # Step 9: If duplicate, skip silently
                    if existing_interaction:
                        continue
                
                # Step 10: Create Interaction record
                interaction = Interaction(
                    workspace_id=workspace.id,
                    lead_id=lead.id,
                    type=InteractionType.WHATSAPP_IN,
                    body=message_text,
                    sender=InteractionSender.BUYER,
                    whatsapp_message_id=message_id,
                    event_metadata={"provider_message_id": message_id}
                )
                db.add(interaction)
                
                # Update lead's last_contacted_at
                lead.last_contacted_at = datetime.now(UTC)
                
                # Step 11: Check for opt-out keywords
                normalized_text = message_text.lower().strip(" .!?,")
                opt_out_keywords = {"stop", "unsubscribe", "stop all", "quit", "remove me", "band karo"}
                
                if normalized_text in opt_out_keywords:
                    # Mark lead as opted out
                    lead.opted_out = True
                    lead.ai_enabled = False
                    
                    # Create opt_out interaction
                    opt_out_interaction = Interaction(
                        workspace_id=workspace.id,
                        lead_id=lead.id,
                        type=InteractionType.OPT_OUT,
                        body=f"Lead opted out via '{message_text}' keyword",
                        sender=InteractionSender.SYSTEM,
                        event_metadata={"opt_out_keyword": message_text}
                    )
                    db.add(opt_out_interaction)
                    
                    # Revoke any active consents
                    active_consents = db.scalars(
                        select(Consent).where(
                            Consent.workspace_id == workspace.id,
                            Consent.lead_id == lead.id,
                            Consent.revoked_at.is_(None)
                        )
                    ).all()
                    
                    for consent in active_consents:
                        consent.revoked_at = datetime.now(UTC)
                
                db.commit()
                processed += 1
    
    # Step 12: Return 200 OK immediately to prevent Meta retries
    return {"status": "ok", "processed": processed}


@router.post("/leads/{workspace_key}", status_code=status.HTTP_201_CREATED)
def public_lead_webhook(workspace_key: str, data: WebhookLeadIn, db: Annotated[Session, Depends(get_db)]):
    workspace = db.scalar(select(Workspace).where(Workspace.settings["webhook_key"].as_string() == workspace_key))
    if not workspace:
        raise HTTPException(status_code=401, detail="Invalid or unknown workspace webhook key.")
    existing = WebhookService.check_idempotency(db, workspace.id, data.submission_id)
    if existing:
        return {"status": "already_processed", "lead_id": str(existing.id), "phone": existing.phone, "assigned_to": str(existing.assigned_to) if existing.assigned_to else None, "score": getattr(existing.score, "value", existing.score), "message": "Submission already recorded."}
    payload = data.model_dump()
    lead, created = WebhookService.intake_lead(db, workspace.id, payload, data.submission_id, data.source or "webhook")
    return {"status": "success", "lead_id": str(lead.id), "created": created, "phone": lead.phone, "assigned_to": str(lead.assigned_to) if lead.assigned_to else None, "score": getattr(lead.score, "value", lead.score)}
