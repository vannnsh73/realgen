"""Tests for Workspace model and WhatsApp configuration"""
import pytest
from datetime import datetime
from uuid import uuid4
from sqlalchemy.orm import Session

from app.models.workspace import Workspace, WhatsAppConfigModel
from app.schemas.workspace import WhatsAppConfigUpdate, WhatsAppConfigResponse, WorkspaceOut


class TestWhatsAppConfigModel:
    """Tests for WhatsAppConfigModel validation"""

    def test_valid_whatsapp_config(self):
        """Test creating a valid WhatsApp configuration"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",
            webhook_key="webhook_key_123",
            status="active",
            connected_at=datetime.utcnow()
        )
        
        assert config.phone_number == "+919876543210"
        assert config.provider == "meta"
        assert config.access_token == "token_abc123"
        assert config.webhook_key == "webhook_key_123"
        assert config.status == "active"
        assert config.connected_at is not None

    def test_valid_phone_number_e164_format(self):
        """Test phone number validation with E.164 format"""
        valid_numbers = [
            "+919876543210",  # India
            "+14155552671",   # USA
            "+441632960000",  # UK
            "+33123456789",   # France
            "+8613800138000", # China (long format)
        ]
        
        for phone in valid_numbers:
            config = WhatsAppConfigModel(
                phone_number=phone,
                provider="meta",
                access_token="token",
                webhook_key="key"
            )
            assert config.phone_number == phone

    def test_invalid_phone_number_format(self):
        """Test phone number validation rejects invalid formats"""
        invalid_numbers = [
            "9876543210",           # Missing +
            "+9",                   # Too short
            "+919876543210999",     # Too long (> 15 digits after +)
            "919876543210",         # Missing +
            "+1",                   # Only country code
            "+0123456789",          # Starts with 0
            "919876543210",         # No + prefix
        ]
        
        for phone in invalid_numbers:
            with pytest.raises(ValueError, match="E.164 format"):
                WhatsAppConfigModel(
                    phone_number=phone,
                    provider="meta",
                    access_token="token",
                    webhook_key="key"
                )

    def test_provider_meta(self):
        """Test provider validation accepts 'meta'"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key"
        )
        assert config.provider == "meta"

    def test_provider_twilio(self):
        """Test provider validation accepts 'twilio'"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="twilio",
            access_token="token",
            webhook_key="key"
        )
        assert config.provider == "twilio"

    def test_provider_invalid(self):
        """Test provider validation rejects invalid providers"""
        invalid_providers = ["invalid", "meta2", "aws", "vonage", ""]
        
        for provider in invalid_providers:
            with pytest.raises(ValueError, match="Provider must be one of"):
                WhatsAppConfigModel(
                    phone_number="+919876543210",
                    provider=provider,
                    access_token="token",
                    webhook_key="key"
                )

    def test_status_pending(self):
        """Test status validation accepts 'pending'"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key",
            status="pending"
        )
        assert config.status == "pending"

    def test_status_active(self):
        """Test status validation accepts 'active'"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key",
            status="active"
        )
        assert config.status == "active"

    def test_status_error(self):
        """Test status validation accepts 'error'"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key",
            status="error",
            error_message="Connection failed"
        )
        assert config.status == "error"
        assert config.error_message == "Connection failed"

    def test_status_invalid(self):
        """Test status validation rejects invalid statuses"""
        invalid_statuses = ["connected", "disabled", "offline", "unknown", ""]
        
        for status in invalid_statuses:
            with pytest.raises(ValueError, match="Status must be one of"):
                WhatsAppConfigModel(
                    phone_number="+919876543210",
                    provider="meta",
                    access_token="token",
                    webhook_key="key",
                    status=status
                )

    def test_status_defaults_to_pending(self):
        """Test that status defaults to 'pending' when not specified"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key"
        )
        assert config.status == "pending"

    def test_connected_at_optional(self):
        """Test that connected_at is optional"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key"
        )
        assert config.connected_at is None

    def test_error_message_optional(self):
        """Test that error_message is optional"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key",
            status="active"
        )
        assert config.error_message is None


class TestWhatsAppConfigUpdate:
    """Tests for WhatsAppConfigUpdate schema validation"""

    def test_valid_update_request(self):
        """Test creating a valid update request"""
        update = WhatsAppConfigUpdate(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",
            webhook_key="webhook_key_123"
        )
        
        assert update.phone_number == "+919876543210"
        assert update.provider == "meta"
        assert update.access_token == "token_abc123"
        assert update.webhook_key == "webhook_key_123"
        assert update.status == "pending"  # defaults

    def test_update_with_status(self):
        """Test update request with explicit status"""
        update = WhatsAppConfigUpdate(
            phone_number="+919876543210",
            provider="twilio",
            access_token="token",
            webhook_key="key",
            status="active"
        )
        
        assert update.status == "active"

    def test_update_validates_phone_number(self):
        """Test that update schema validates phone number"""
        with pytest.raises(ValueError, match="E.164 format"):
            WhatsAppConfigUpdate(
                phone_number="919876543210",  # Invalid
                provider="meta",
                access_token="token",
                webhook_key="key"
            )

    def test_update_validates_provider(self):
        """Test that update schema validates provider"""
        with pytest.raises(ValueError, match="Provider must be one of"):
            WhatsAppConfigUpdate(
                phone_number="+919876543210",
                provider="invalid",
                access_token="token",
                webhook_key="key"
            )


class TestWorkspaceModel:
    """Tests for Workspace model with WhatsApp configuration"""

    def test_create_workspace_without_whatsapp_config(self):
        """Test creating a workspace without WhatsApp config"""
        workspace = Workspace(
            name="Test Workspace",
            key="test_workspace_key_123"
        )
        
        assert workspace.name == "Test Workspace"
        assert workspace.key == "test_workspace_key_123"
        assert workspace.whatsapp_config is None
        assert workspace.get_whatsapp_config() is None

    def test_create_workspace_with_whatsapp_config(self):
        """Test creating a workspace with WhatsApp config"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",
            webhook_key="webhook_key_123",
            status="active"
        )
        
        workspace = Workspace(
            name="Test Workspace",
            key="test_workspace_key_123",
            whatsapp_config=config.model_dump()
        )
        
        assert workspace.name == "Test Workspace"
        assert workspace.whatsapp_config is not None
        
        # Verify we can parse it back
        parsed = workspace.get_whatsapp_config()
        assert parsed is not None
        assert parsed.phone_number == "+919876543210"
        assert parsed.provider == "meta"
        assert parsed.status == "active"

    def test_set_whatsapp_config(self):
        """Test setting WhatsApp config on existing workspace"""
        workspace = Workspace(
            name="Test Workspace",
            key="test_workspace_key_123"
        )
        
        # Initially no config
        assert workspace.whatsapp_config is None
        
        # Set config
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",
            webhook_key="webhook_key_123"
        )
        
        workspace.set_whatsapp_config(config)
        
        assert workspace.whatsapp_config is not None
        parsed = workspace.get_whatsapp_config()
        assert parsed.phone_number == "+919876543210"

    def test_clear_whatsapp_config(self):
        """Test clearing WhatsApp config"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",
            webhook_key="webhook_key_123"
        )
        
        workspace = Workspace(
            name="Test Workspace",
            key="test_workspace_key_123",
            whatsapp_config=config.model_dump()
        )
        
        # Verify it's set
        assert workspace.get_whatsapp_config() is not None
        
        # Clear it
        workspace.set_whatsapp_config(None)
        assert workspace.whatsapp_config is None
        assert workspace.get_whatsapp_config() is None

    def test_workspace_is_optional_field(self):
        """Test that workspace can exist without WhatsApp config (backward compatibility)"""
        workspace = Workspace(
            name="Legacy Workspace",
            key="legacy_key"
        )
        
        # Should be valid even without WhatsApp config
        assert workspace.id is not None
        assert workspace.name == "Legacy Workspace"
        assert workspace.whatsapp_config is None

    def test_workspace_defaults(self):
        """Test workspace defaults are set correctly"""
        workspace = Workspace(
            name="Test",
            key="test_key"
        )
        
        assert workspace.settings == {}
        assert workspace.whatsapp_config is None
        assert workspace.plan == "starter"


class TestWorkspaceOutSchema:
    """Tests for WorkspaceOut schema with WhatsApp config handling"""

    def test_workspace_out_excludes_access_token(self):
        """Test that access_token is NOT included in API responses"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token_abc123",  # Should NOT appear in response
            webhook_key="webhook_key_123",
            status="active"
        )
        
        workspace = Workspace(
            name="Test Workspace",
            key="test_key",
            whatsapp_config=config.model_dump()
        )
        
        # Convert to response schema
        response = WorkspaceOut.from_orm_with_whatsapp(workspace)
        
        # Verify access_token is not in the response
        assert response.whatsapp_config is not None
        assert response.whatsapp_config.phone_number == "+919876543210"
        assert response.whatsapp_config.provider == "meta"
        assert response.whatsapp_config.webhook_key == "webhook_key_123"
        assert response.whatsapp_config.status == "active"
        
        # Most important: verify access_token is not present
        response_dict = response.model_dump()
        if response_dict.get("whatsapp_config"):
            assert "access_token" not in response_dict["whatsapp_config"]

    def test_workspace_out_with_no_config(self):
        """Test WorkspaceOut with no WhatsApp config"""
        workspace = Workspace(
            name="Test Workspace",
            key="test_key"
        )
        
        response = WorkspaceOut.from_orm_with_whatsapp(workspace)
        
        assert response.whatsapp_config is None

    def test_workspace_out_includes_other_fields(self):
        """Test that WorkspaceOut includes all other required fields"""
        config = WhatsAppConfigModel(
            phone_number="+919876543210",
            provider="meta",
            access_token="token",
            webhook_key="key",
            status="active"
        )
        
        workspace = Workspace(
            name="Premium Workspace",
            key="premium_key",
            plan="enterprise",
            whatsapp_config=config.model_dump()
        )
        
        response = WorkspaceOut.from_orm_with_whatsapp(workspace)
        
        assert response.name == "Premium Workspace"
        assert response.plan == "enterprise"
        assert response.created_at is not None
        assert response.settings == {}


class TestWhatsAppConfigResponse:
    """Tests for WhatsAppConfigResponse schema"""

    def test_response_schema_fields(self):
        """Test that response schema includes only appropriate fields"""
        response = WhatsAppConfigResponse(
            phone_number="+919876543210",
            provider="meta",
            webhook_key="webhook_key_123",
            status="active"
        )
        
        assert response.phone_number == "+919876543210"
        assert response.provider == "meta"
        assert response.webhook_key == "webhook_key_123"
        assert response.status == "active"
        assert response.connected_at is None
        assert response.error_message is None

    def test_response_schema_with_timestamps(self):
        """Test response schema with connected_at timestamp"""
        now = datetime.utcnow()
        response = WhatsAppConfigResponse(
            phone_number="+919876543210",
            provider="twilio",
            webhook_key="key",
            status="active",
            connected_at=now
        )
        
        assert response.connected_at == now

    def test_response_schema_with_error(self):
        """Test response schema with error status and message"""
        response = WhatsAppConfigResponse(
            phone_number="+919876543210",
            provider="meta",
            webhook_key="key",
            status="error",
            error_message="Failed to verify credentials"
        )
        
        assert response.status == "error"
        assert response.error_message == "Failed to verify credentials"

    def test_no_access_token_in_response_schema(self):
        """Test that access_token field doesn't exist in response schema"""
        response = WhatsAppConfigResponse(
            phone_number="+919876543210",
            provider="meta",
            webhook_key="key",
            status="active"
        )
        
        response_dict = response.model_dump()
        assert "access_token" not in response_dict
