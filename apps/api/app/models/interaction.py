from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InteractionType(str, Enum):
    WHATSAPP_IN = "whatsapp_in"
    WHATSAPP_OUT = "whatsapp_out"
    NOTE = "note"
    STATUS_CHANGE = "status_change"
    CALL_LOG = "call_log"
    INTAKE = "intake"
    MERGE = "merge"
    OPT_OUT = "opt_out"
    HANDOFF = "handoff"


class InteractionSender(str, Enum):
    AI = "ai"
    AGENT = "agent"
    BUYER = "buyer"
    SYSTEM = "system"


class Interaction(Base):
    __tablename__ = "interactions"
    __table_args__ = (Index("lead_interactions_timeline_idx", "workspace_id", "lead_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workspaces.id"), index=True)
    lead_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("leads.id"), index=True)
    type: Mapped[InteractionType] = mapped_column(String(30), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sender: Mapped[InteractionSender] = mapped_column(String(20), default=InteractionSender.SYSTEM, nullable=False)
    event_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, nullable=False)
    template_name: Mapped[str | None] = mapped_column(String(120))
    
    # Phase 3: WhatsApp fields for idempotency tracking
    whatsapp_message_id: Mapped[str | None] = mapped_column(String(255), index=True)  # Meta message ID for idempotency
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
