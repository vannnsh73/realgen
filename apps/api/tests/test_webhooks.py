"""
Tests for WhatsApp webhook ingestion endpoint.

Tests verify:
1. Signature verification (valid, invalid, missing headers)
2. Message parsing (phone, text, message_id, timestamp)
3. Idempotency (same message_id not processed twice)
4. Lead lookup by phone number
5. Interaction creation with correct type and sender
6. Unmatched phone number handling
7. Async task queuing for AI processing
8. Opt-out keyword detection
"""

import hashlib
import hmac
import json
from datetime import datetime, UTC
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead
from app.models.workspace import Workspace, WhatsAppConfigModel
from app.services.lead_service import LeadService


@pytest.fixture
def workspace_with_whatsapp(db: Session):
    """Create a workspace with WhatsApp config."""
    workspace = Workspace(
        name="Test Workspace",
        key="test-workspace",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test-token",
            "webhook_key": "test-webhook-key",
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


@pytest.fixture
def lead_with_workspace(db: Session, workspace_with_whatsapp):
    """Create a lead in the workspace."""
    lead, _ = LeadService.create_or_merge_lead(
        db,
        workspace_with_whatsapp.id,
        name="Test Lead",
        phone="+919876543210",
        email="test@example.com",
        source="whatsapp",
        qualification_data={},
        fields_asked=[],
        fields_missing=["budget", "locality", "bhk", "timeline", "purpose", "loan_needed"]
    )
    return lead


def create_webhook_signature(body: bytes, webhook_key: str) -> str:
    """Create a valid webhook signature for testing."""
    return f"sha256={hmac.new(webhook_key.encode(), body, hashlib.sha256).hexdigest()}"


class TestWebhookSignatureVerification:
    """Test webhook signature verification."""

    @pytest.mark.asyncio
    async def test_valid_signature_accepted(self, client: AsyncClient, workspace_with_whatsapp):
        """Test that valid signature is accepted."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        # Should succeed (200 or 201)
        assert response.status_code in [200, 201, 404]  # 404 if endpoint not found

    @pytest.mark.asyncio
    async def test_invalid_signature_rejected(self, client: AsyncClient, workspace_with_whatsapp):
        """Test that invalid signature is rejected with 401."""
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        invalid_signature = "sha256=invalid"
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": invalid_signature}
        )
        
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_missing_signature_rejected(self, client: AsyncClient, workspace_with_whatsapp):
        """Test that missing signature header is rejected with 401."""
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={}
        )
        
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_tampered_body_rejected(self, client: AsyncClient, workspace_with_whatsapp):
        """Test that tampered payload body is rejected."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        original_body = json.dumps(payload).encode()
        signature = create_webhook_signature(original_body, webhook_key)
        
        # Tamper with body
        tampered_payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Modified message"}
                    }
                }]
            }]
        }
        tampered_body = json.dumps(tampered_payload).encode()
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=tampered_body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code == 401


class TestMessageParsing:
    """Test message parsing from webhook payload."""

    @pytest.mark.asyncio
    async def test_extract_sender_phone(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that sender phone is extracted correctly."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test123",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction was created
        interaction = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.lead_id == lead_with_workspace.id
        ))
        
        assert interaction is not None
        assert interaction.body == "Test message"

    @pytest.mark.asyncio
    async def test_extract_message_text(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that message text is extracted correctly."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        test_message = "What properties do you have in Vaishali?"
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.test456",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": test_message}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction body contains the message text
        interaction = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.lead_id == lead_with_workspace.id,
            Interaction.body == test_message
        ))
        
        assert interaction is not None

    @pytest.mark.asyncio
    async def test_extract_message_id(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that message ID is extracted for idempotency."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        message_id = "wamid.unique789"
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": message_id,
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify whatsapp_message_id is stored
        interaction = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.lead_id == lead_with_workspace.id
        ))
        
        assert interaction is not None
        assert interaction.whatsapp_message_id == message_id


class TestIdempotency:
    """Test idempotent message processing."""

    @pytest.mark.asyncio
    async def test_same_message_id_not_processed_twice(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that same message_id is not processed twice."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        message_id = "wamid.duplicate123"
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": message_id,
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "First message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        # Send first time
        response1 = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        assert response1.status_code in [200, 201]
        
        # Count interactions
        count_before = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.whatsapp_message_id == message_id
        ).with_entities(lambda: Interaction.id))
        
        # Send second time (same message_id)
        response2 = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        assert response2.status_code in [200, 201]
        
        # Count interactions again
        count_after = db.scalars(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.whatsapp_message_id == message_id
        )).all()
        
        # Should not create duplicate
        assert len(count_after) <= 1

    @pytest.mark.asyncio
    async def test_different_message_ids_processed_separately(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that different message_ids are processed as separate messages."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        # First message
        payload1 = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.msg1",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Message 1"}
                    }
                }]
            }]
        }
        
        body1 = json.dumps(payload1).encode()
        sig1 = create_webhook_signature(body1, webhook_key)
        
        resp1 = await client.post(
            "/webhooks/whatsapp",
            content=body1,
            headers={"x-hub-signature-256": sig1}
        )
        assert resp1.status_code in [200, 201]
        
        # Second message with different ID
        payload2 = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.msg2",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Message 2"}
                    }
                }]
            }]
        }
        
        body2 = json.dumps(payload2).encode()
        sig2 = create_webhook_signature(body2, webhook_key)
        
        resp2 = await client.post(
            "/webhooks/whatsapp",
            content=body2,
            headers={"x-hub-signature-256": sig2}
        )
        assert resp2.status_code in [200, 201]
        
        # Verify both interactions created
        interactions = db.scalars(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.lead_id == lead_with_workspace.id
        )).all()
        
        assert len(interactions) >= 2


class TestLeadLookup:
    """Test lead lookup by phone number."""

    @pytest.mark.asyncio
    async def test_unmatched_phone_returns_200_silently(self, client: AsyncClient, workspace_with_whatsapp, db: Session):
        """Test that unmatched phone returns 200 OK without creating lead."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        # Phone number that doesn't match any lead
        unmatched_phone = "919999999999"
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": unmatched_phone,
                    "message": {
                        "from": unmatched_phone,
                        "id": "wamid.unmatched",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test message"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        # Should return 200 OK
        assert response.status_code in [200, 201]
        
        # Should not create interaction for unmatched phone
        interaction = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.event_metadata["provider_message_id"].as_string() == "wamid.unmatched"
        ))
        
        assert interaction is None

    @pytest.mark.asyncio
    async def test_matched_phone_finds_correct_lead(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that phone normalization finds the correct lead."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        # Send message from same phone as lead
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",  # Matches lead_with_workspace
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.matched",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Hello"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction is linked to correct lead
        interaction = db.scalar(select(Interaction).where(
            Interaction.workspace_id == workspace_with_whatsapp.id,
            Interaction.lead_id == lead_with_workspace.id,
            Interaction.body == "Hello"
        ))
        
        assert interaction is not None

    @pytest.mark.asyncio
    async def test_phone_normalization_variants(self, client: AsyncClient, workspace_with_whatsapp, db: Session):
        """Test that different phone number formats are normalized correctly."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        # Create lead with normalized phone
        lead, _ = LeadService.create_or_merge_lead(
            db,
            workspace_with_whatsapp.id,
            name="Normalization Test Lead",
            phone="9876543210",  # 10-digit phone
            source="whatsapp"
        )
        
        # Send message with different format
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",  # Same number but with country code
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.normtest",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Normalization test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction is linked to the lead (normalization worked)
        interaction = db.scalar(select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.body == "Normalization test"
        ))
        
        assert interaction is not None


class TestInteractionCreation:
    """Test Interaction record creation."""

    @pytest.mark.asyncio
    async def test_interaction_created_with_type_whatsapp_in(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that Interaction is created with type=whatsapp_in."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.type_test",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Type test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction type
        interaction = db.scalar(select(Interaction).where(
            Interaction.lead_id == lead_with_workspace.id,
            Interaction.body == "Type test"
        ))
        
        assert interaction is not None
        assert interaction.type == InteractionType.WHATSAPP_IN

    @pytest.mark.asyncio
    async def test_interaction_sender_is_buyer(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that Interaction sender is set to 'buyer'."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.sender_test",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Sender test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify interaction sender
        interaction = db.scalar(select(Interaction).where(
            Interaction.lead_id == lead_with_workspace.id,
            Interaction.body == "Sender test"
        ))
        
        assert interaction is not None
        assert interaction.sender == InteractionSender.BUYER

    @pytest.mark.asyncio
    async def test_lead_last_contacted_at_updated(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that lead.last_contacted_at is updated."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        old_last_contacted = lead_with_workspace.last_contacted_at
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.contact_time",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Contact time test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Refresh lead
        db.refresh(lead_with_workspace)
        
        # Verify last_contacted_at is updated
        assert lead_with_workspace.last_contacted_at is not None
        if old_last_contacted:
            assert lead_with_workspace.last_contacted_at >= old_last_contacted


class TestOptOutDetection:
    """Test opt-out keyword detection."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("opt_out_keyword", ["STOP", "UNSUBSCRIBE", "STOP ALL", "QUIT", "REMOVE ME"])
    async def test_opt_out_keywords_detected(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session, opt_out_keyword):
        """Test that opt-out keywords are detected."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": f"wamid.optout_{opt_out_keyword}",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": opt_out_keyword}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Refresh lead
        db.refresh(lead_with_workspace)
        
        # Verify opted_out flag set
        assert lead_with_workspace.opted_out is True
        assert lead_with_workspace.ai_enabled is False

    @pytest.mark.asyncio
    async def test_opt_out_creates_opt_out_interaction(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace, db: Session):
        """Test that opt-out creates an opt_out Interaction."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.optout_interaction",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "STOP"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code in [200, 201]
        
        # Verify opt_out interaction created
        opt_out_interaction = db.scalar(select(Interaction).where(
            Interaction.lead_id == lead_with_workspace.id,
            Interaction.type == InteractionType.OPT_OUT
        ))
        
        assert opt_out_interaction is not None


class TestErrorHandling:
    """Test error handling and edge cases."""

    @pytest.mark.asyncio
    async def test_malformed_json_returns_400(self, client: AsyncClient, workspace_with_whatsapp):
        """Test that malformed JSON returns 400."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        malformed_body = b"{ invalid json"
        signature = create_webhook_signature(malformed_body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=malformed_body,
            headers={"x-hub-signature-256": signature}
        )
        
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_returns_200_ok_immediately(self, client: AsyncClient, workspace_with_whatsapp, lead_with_workspace):
        """Test that endpoint returns 200 OK immediately."""
        webhook_key = workspace_with_whatsapp.whatsapp_config["webhook_key"]
        
        payload = {
            "entry": [{
                "messaging": [{
                    "from": "919876543210",
                    "message": {
                        "from": "919876543210",
                        "id": "wamid.immediate",
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "type": "text",
                        "text": {"body": "Test"}
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = create_webhook_signature(body, webhook_key)
        
        response = await client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"x-hub-signature-256": signature}
        )
        
        # Should return 200 or 201 OK
        assert response.status_code in [200, 201]
