import re
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, field_validator

from app.core.database import Base


# E.164 format: starts with +, followed by 1-15 digits
E164_PHONE_REGEX = r"^\+[1-9]\d{1,14}$"
VALID_PROVIDERS = {"meta", "twilio"}
VALID_STATUSES = {"pending", "active", "error"}


class WhatsAppConfigModel(BaseModel):
    """WhatsApp configuration for a workspace"""
    phone_number: str  # E.164 format: +919876543210
    provider: str  # "meta" or "twilio"
    access_token: str  # Token for API calls
    webhook_key: str  # Secret key for signature verification
    connected_at: Optional[datetime] = None
    status: str = "pending"  # "active" | "pending" | "error"
    error_message: Optional[str] = None

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validate phone number is in E.164 format"""
        if not re.match(E164_PHONE_REGEX, v):
            raise ValueError(
                f"Phone number must be in E.164 format (e.g., +919876543210). Got: {v}"
            )
        return v

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate provider is one of the supported values"""
        if v not in VALID_PROVIDERS:
            raise ValueError(
                f"Provider must be one of {VALID_PROVIDERS}. Got: {v}"
            )
        return v.lower()

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate status is one of the valid values"""
        if v not in VALID_STATUSES:
            raise ValueError(
                f"Status must be one of {VALID_STATUSES}. Got: {v}"
            )
        return v.lower()

    class Config:
        """Pydantic config"""
        use_enum_values = True


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    plan: Mapped[str] = mapped_column(String(40), default="starter", nullable=False)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    whatsapp_config: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __init__(self, **kwargs):
        kwargs.setdefault("settings", {})
        if "whatsapp_config" not in kwargs:
            kwargs["whatsapp_config"] = None
        super().__init__(**kwargs)

    def get_whatsapp_config(self) -> Optional[WhatsAppConfigModel]:
        """Parse and return WhatsApp config as model"""
        if self.whatsapp_config:
            try:
                return WhatsAppConfigModel(**self.whatsapp_config)
            except Exception:
                return None
        return None

    def set_whatsapp_config(self, config: Optional[WhatsAppConfigModel]) -> None:
        """Set WhatsApp config from model"""
        if config:
            self.whatsapp_config = config.model_dump()
        else:
            self.whatsapp_config = None
