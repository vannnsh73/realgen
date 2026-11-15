import hmac
import re
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.consent import Consent
from app.models.interaction import Interaction
from app.models.lead import Lead, LeadStatus
from app.services.lead_service import LeadService


class WebhookService:
    @staticmethod
    def verify_webhook_signature(token: str, expected_token: str) -> bool:
        return hmac.compare_digest(token, expected_token)

    @staticmethod
    def intake_lead(db: Session, workspace_id: UUID, payload: dict[str, Any], submission_id: str | None = None, source: str = "webhook") -> tuple[Lead, bool]:
        budget_text = str(payload.get("budget") or "")
        digits = re.sub(r"[^\d]", "", budget_text)
        bhk_match = re.search(r"\d+", str(payload.get("bhk") or ""))
        budget = float(digits) if digits else None
        qualification = {"budget_min": budget, "budget_max": budget, "locality": payload.get("locality"), "bhk": int(bhk_match.group()) if bhk_match else None, "timeline": None, "purpose": None, "loan_needed": None}
        utm = {key: payload.get(key) for key in ("utm_source", "utm_medium", "utm_campaign")}
        lead, created = LeadService.create_or_merge_lead(
            db, workspace_id, name=(payload.get("name") or "Website inquiry").strip(),
            phone=str(payload.get("phone") or ""), email=(payload.get("email") or "").strip() or None,
            source=source, campaign=payload.get("campaign"), utm=utm, qualification=qualification,
            status=LeadStatus.NEW, inbound_message=payload.get("message"),
        )
        if payload.get("whatsapp_consent"):
            active_consent = db.scalar(select(Consent).where(Consent.workspace_id == workspace_id, Consent.lead_id == lead.id, Consent.revoked_at.is_(None)).limit(1))
            if not active_consent:
                db.add(Consent(workspace_id=workspace_id, lead_id=lead.id, wording="I agree to receive WhatsApp messages about this inquiry. I can opt out at any time.", source=source))
                lead.opted_out = False
        intake = db.scalar(select(Interaction).where(Interaction.workspace_id == workspace_id, Interaction.lead_id == lead.id, Interaction.type == "intake").order_by(Interaction.created_at.desc()).limit(1))
        if submission_id and intake:
            intake.event_metadata = {**(intake.event_metadata or {}), "submission_id": submission_id}
        db.commit()
        db.refresh(lead)
        return lead, created

    @staticmethod
    def check_idempotency(db: Session, workspace_id: UUID, submission_id: str | None) -> Lead | None:
        if not submission_id:
            return None
        intake = db.scalar(select(Interaction).where(Interaction.workspace_id == workspace_id, Interaction.event_metadata["submission_id"].as_string() == submission_id).limit(1))
        if not intake:
            return None
        return db.scalar(select(Lead).where(Lead.id == intake.lead_id, Lead.workspace_id == workspace_id))
