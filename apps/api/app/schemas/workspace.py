from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4
from pydantic import BaseModel, field_validator
import re


# E.164 format: starts with +, followed by 1-15 digits
E164_PHONE_REGEX = r"^\+[1-9]\d{1,14}$"
VALID_PROVIDERS = {"meta", "twilio"}
VALID_STATUSES = {"pending", "active", "error"}


class WhatsAppConfigResponse(BaseModel):
    """WhatsApp config response - excludes sensitive data"""
    phone_number: Optional[str] = None
    provider: Optional[str] = None
    webhook_key: Optional[str] = None
    connected_at: Optional[datetime] = None
    status: Optional[str] = None
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class WhatsAppConfigUpdate(BaseModel):
    """WhatsApp config update request - includes write-only access_token"""
    phone_number: str
    provider: str
    access_token: str  # Write-only: not returned in responses
    webhook_key: str
    status: Optional[str] = "pending"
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
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        """Validate status is one of the valid values"""
        if v and v not in VALID_STATUSES:
            raise ValueError(
                f"Status must be one of {VALID_STATUSES}. Got: {v}"
            )
        return v.lower() if v else "pending"

    class Config:
        use_enum_values = True


class WorkspaceBase(BaseModel):
    name: str


class WorkspaceCreate(WorkspaceBase):
    pass


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None
    whatsapp_config: Optional[WhatsAppConfigUpdate] = None


class WorkspaceOut(WorkspaceBase):
    id: str
    plan: str
    settings: Dict[str, Any]
    created_at: datetime
    model_config = {
        "from_attributes": True,
        "extra": "ignore"  # Ignore any extra fields from the model that aren't in the schema
    }
