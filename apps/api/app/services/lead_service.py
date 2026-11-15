import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead, LeadScore, LeadStatus
from app.models.user import User, UserRole
from app.models.workspace import Workspace


class LeadService:
    @staticmethod
    def normalize_phone(raw_phone: str) -> str:
        cleaned = re.sub(r"[^\d+]", "", raw_phone.strip())
        if cleaned.startswith("+"):
            return cleaned
        if cleaned.startswith("0") and len(cleaned) == 11:
            cleaned = cleaned[1:]
        if cleaned.startswith("91") and len(cleaned) == 12:
            return f"+{cleaned}"
        if len(cleaned) == 10:
            return f"+91{cleaned}"
        return f"+{cleaned}"

    @staticmethod
    def calculate_score(qualification: dict[str, Any], status: LeadStatus, source: str | None = None) -> tuple[LeadScore, list[str]]:
        status_value = status.value if isinstance(status, LeadStatus) else str(status)
        if status_value in {LeadStatus.SITE_VISIT.value, LeadStatus.NEGOTIATION.value, LeadStatus.WON.value}:
            return LeadScore.HOT, [f"High-intent stage reached: {status_value}"]
        if status_value == LeadStatus.LOST.value:
            return LeadScore.COLD, ["Deal marked as lost"]
        points = 0
        reasons: list[str] = []
        if qualification.get("budget_min") or qualification.get("budget_max"):
            points += 1
            reasons.append("Budget range defined")
        if qualification.get("locality"):
            points += 1
            reasons.append(f"Target locality: {qualification['locality']}")
        if qualification.get("bhk"):
            points += 1
            reasons.append(f"Property configuration: {qualification['bhk']} BHK")
        timeline = str(qualification.get("timeline") or "").lower()
        if "30 days" in timeline or "immediate" in timeline or "ready" in timeline:
            points += 2
            reasons.append("Immediate buying timeline (< 30 days)")
        if points >= 3:
            return LeadScore.HOT, reasons
        if points >= 1 or status_value == LeadStatus.QUALIFIED.value:
            if status_value == LeadStatus.QUALIFIED.value:
                reasons.append("Qualified by broker or AI")
            return LeadScore.WARM, reasons
        return LeadScore.COLD, ["Incomplete qualification details"]

    @staticmethod
    def create_or_merge_lead(
        db: Session,
        workspace_id: UUID,
        *,
        name: str,
        phone: str,
        email: str | None = None,
        source: str = "direct",
        campaign: str | None = None,
        utm: dict[str, Any] | None = None,
        qualification: dict[str, Any] | None = None,
        qualification_data: dict[str, Any] | None = None,
        fields_asked: list[str] | None = None,
        fields_missing: list[str] | None = None,
        last_question: str | None = None,
        matched_properties: list[str] | None = None,
        tags: list[str] | None = None,
        status: LeadStatus = LeadStatus.NEW,
        assigned_to: UUID | None = None,
        inbound_message: str | None = None,
    ) -> tuple[Lead, bool]:
        normalized_phone = LeadService.normalize_phone(phone)
        existing = db.scalar(select(Lead).where(Lead.workspace_id == workspace_id, Lead.phone == normalized_phone))
        if existing:
            if name and not existing.name:
                existing.name = name.strip()
            if email and not existing.email:
                existing.email = email.strip()
            existing.tags = list(set(existing.tags or []) | set(tags or []))
            existing.qualification = dict({
                **(existing.qualification or {}),
                **{key: value for key, value in (qualification or {}).items() if value is not None and (existing.qualification or {}).get(key) is None},
            })
            # Phase 3: Merge qualification_data
            if qualification_data:
                existing_qdata = existing.qualification_data or {}
                existing_qdata.update({k: v for k, v in qualification_data.items() if v is not None and existing_qdata.get(k) is None})
                existing.qualification_data = existing_qdata
            if fields_asked:
                existing.fields_asked = list(set(existing.fields_asked or []) | set(fields_asked))
            if fields_missing:
                existing.fields_missing = list(set(existing.fields_missing or []) | set(fields_missing))
            if last_question:
                existing.last_question = last_question
            if matched_properties:
                existing.matched_properties = list(set(existing.matched_properties or []) | set(matched_properties))
            
            existing.score, existing.score_reasons = LeadService.calculate_score(existing.qualification, existing.status, existing.source)
            existing.updated_at = datetime.now(UTC)
            existing.last_contacted_at = datetime.now(UTC)
            db.add(Interaction(workspace_id=workspace_id, lead_id=existing.id, type=InteractionType.MERGE, body=f"Duplicate inquiry received from {source}.", sender=InteractionSender.SYSTEM, event_metadata={"source": source}))
            db.commit()
            db.refresh(existing)
            return existing, False

        qualification_data_value = {
            "budget_min": None, "budget_max": None, "locality": None, "bhk": None,
            "timeline": None, "purpose": None, "loan_needed": None,
        }
        qualification_data_value.update(qualification_data or {})
        
        qualification_value = {
            "budget_min": None, "budget_max": None, "locality": None, "bhk": None,
            "timeline": None, "purpose": None, "loan_needed": None,
        }
        qualification_value.update(qualification or {})
        
        if assigned_to is None:
            users = db.scalars(select(User).where(User.workspace_id == workspace_id, User.active.is_(True)).order_by(User.created_at)).all()
            agents = [user for user in users if getattr(user.role, "value", user.role) == UserRole.AGENT.value] or users
            if agents:
                workspace = db.get(Workspace, workspace_id)
                index = int((workspace.settings or {}).get("round_robin_index", 0)) if workspace else 0
                assigned_to = agents[index % len(agents)].id
                if workspace:
                    workspace.settings = {**workspace.settings, "round_robin_index": index + 1}
        score, reasons = LeadService.calculate_score(qualification_value, status, source)
        now = datetime.now(UTC)
        lead = Lead(
            workspace_id=workspace_id, 
            name=name.strip() if name else "New Inbound Lead", 
            phone=normalized_phone, 
            email=email, 
            source=source, 
            campaign=campaign, 
            utm=utm or {}, 
            status=status, 
            score=score, 
            score_reasons=reasons, 
            qualification=qualification_value, 
            qualification_data=qualification_data_value,  # Phase 3
            fields_asked=fields_asked or [],  # Phase 3
            fields_missing=fields_missing or [],  # Phase 3
            last_question=last_question,  # Phase 3
            matched_properties=matched_properties or [],  # Phase 3
            assigned_to=assigned_to, 
            tags=tags or [], 
            created_at=now, 
            updated_at=now, 
            last_contacted_at=now
        )
        db.add(lead)
        db.flush()
        db.add(Interaction(workspace_id=workspace_id, lead_id=lead.id, type=InteractionType.INTAKE, body=f"Lead captured via {source}." + (f" Initial inquiry: {inbound_message[:500]}" if inbound_message else ""), sender=InteractionSender.SYSTEM, event_metadata={"source": source, "campaign": campaign}))
        db.commit()
        db.refresh(lead)
        return lead, True

    @staticmethod
    def get_lead(db: Session, lead_id: UUID, workspace_id: UUID, current_user: User) -> Lead | None:
        lead = db.scalar(select(Lead).where(Lead.id == lead_id, Lead.workspace_id == workspace_id))
        if lead and current_user.role == UserRole.AGENT and lead.assigned_to != current_user.id:
            return None
        return lead
