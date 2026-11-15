"""
Test Phase 3: WhatsApp Webhook Ingestion (Task 3)

Tests for POST /api/v1/webhooks/whatsapp endpoint:
- Signature verification
- Message parsing and extraction
- Lead lookup by phone
- Idempotency checking
- Interaction creation
- Phone normalization
"""

import hashlib
import hmac
import json
from uuid import uuid4

from app.models.interaction import InteractionType, InteractionSender
from app.models.lead import Lead
from app.models.workspace import Workspace


# Test 1: Valid signature is accepted
async def test_whatsapp_webhook_valid_signature(client, db):
    """Test valid signature is accepted"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp"
    )
    db.add(lead)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": "919876543210",
                        "id": "wamid_meta_msg_12345",
                        "text": {"body": "Hello, I'm interested in properties"},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_whatsapp_webhook_invalid_signature(client, db):
    """Test invalid signature returns 403"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    payload = {"entry": []}
    body = json.dumps(payload).encode()
    bad_signature = "sha256=invalid_signature_12345"
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": bad_signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 403
    assert "Invalid signature" in response.json()["detail"]


@pytest.mark.asyncio
async def test_whatsapp_webhook_missing_signature_header(client, db):
    """Test missing X-Hub-Signature header returns 400"""
    payload = {"entry": []}
    body = json.dumps(payload).encode()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"Content-Type": "application/json"}
    )
    
    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_whatsapp_webhook_malformed_json(client, db):
    """Test malformed JSON returns 400"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    bad_json = b"{ invalid json }"
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        bad_json,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=bad_json,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 400
    assert "JSON" in response.json()["detail"]


@pytest.mark.asyncio
async def test_whatsapp_webhook_extracts_message_fields(client, db):
    """Test message fields are extracted correctly"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp"
    )
    db.add(lead)
    db.commit()
    
    message_text = "I'm interested in 3 BHK near Vaishali Nagar"
    message_id = "wamid_meta_msg_unique_123"
    sender_phone = "919876543210"
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": sender_phone,
                        "id": message_id,
                        "text": {"body": message_text},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    
    from sqlalchemy import select
    from app.models.interaction import Interaction
    
    db.refresh(lead)
    
    interaction = db.scalar(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.WHATSAPP_IN
        )
    )
    
    assert interaction is not None
    assert interaction.body == message_text
    assert interaction.sender == InteractionSender.BUYER
    assert interaction.whatsapp_message_id == message_id


@pytest.mark.asyncio
async def test_whatsapp_webhook_phone_normalization(client, db):
    """Test phone normalization handles various formats"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    test_cases = [
        ("919876543210", "+919876543210"),
        ("9876543210", "+919876543210"),
        ("+919876543210", "+919876543210"),
    ]
    
    for phone_input, normalized in test_cases:
        lead = Lead(
            id=uuid4(),
            workspace_id=workspace_id,
            name=f"Lead {phone_input}",
            phone=normalized,
            source="whatsapp"
        )
        db.add(lead)
        db.commit()
        
        payload = {
            "entry": [{
                "changes": [{
                    "value": {
                        "metadata": {"phone_number_id": phone_number_id},
                        "messages": [{
                            "from": phone_input,
                            "id": f"wamid_msg_{phone_input}",
                            "text": {"body": "Test message"},
                            "timestamp": "1672531200"
                        }]
                    }
                }]
            }]
        }
        
        body = json.dumps(payload).encode()
        signature = "sha256=" + hmac.new(
            webhook_key.encode(),
            body,
            hashlib.sha256
        ).hexdigest()
        
        response = await client.post(
            "/api/v1/webhooks/whatsapp",
            content=body,
            headers={
                "X-Hub-Signature-256": signature,
                "Content-Type": "application/json"
            }
        )
        
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_whatsapp_webhook_unmatched_phone_returns_200(client, db):
    """Test unmatched phone returns 200 OK silently"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": "919999999999",
                        "id": "wamid_msg_unmatched",
                        "text": {"body": "Hello"},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    
    from sqlalchemy import select
    from app.models.interaction import Interaction
    
    interactions = db.scalars(
        select(Interaction).where(
            Interaction.workspace_id == workspace_id
        )
    ).all()
    
    assert len(interactions) == 0


@pytest.mark.asyncio
async def test_whatsapp_webhook_idempotency_check(client, db):
    """Test duplicate message_id is not processed twice"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    message_id = "wamid_msg_unique_12345"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp"
    )
    db.add(lead)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": "919876543210",
                        "id": message_id,
                        "text": {"body": "First message"},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response1 = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response1.status_code == 200
    
    from sqlalchemy import select
    from app.models.interaction import Interaction
    
    interactions_after_first = db.scalars(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.WHATSAPP_IN
        )
    ).all()
    
    assert len(interactions_after_first) == 1
    
    response2 = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response2.status_code == 200
    
    interactions_after_second = db.scalars(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.WHATSAPP_IN
        )
    ).all()
    
    assert len(interactions_after_second) == 1


@pytest.mark.asyncio
async def test_whatsapp_webhook_returns_200_immediately(client, db):
    """Test webhook returns 200 OK immediately to prevent Meta retries"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp"
    )
    db.add(lead)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": "919876543210",
                        "id": "wamid_msg_test",
                        "text": {"body": "Test message"},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_whatsapp_webhook_handles_multiple_messages(client, db):
    """Test webhook handles multiple messages in single payload"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp"
    )
    db.add(lead)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [
                        {
                            "from": "919876543210",
                            "id": "wamid_msg_1",
                            "text": {"body": "Message 1"},
                            "timestamp": "1672531200"
                        },
                        {
                            "from": "919876543210",
                            "id": "wamid_msg_2",
                            "text": {"body": "Message 2"},
                            "timestamp": "1672531201"
                        }
                    ]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    
    from sqlalchemy import select
    from app.models.interaction import Interaction
    
    interactions = db.scalars(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.WHATSAPP_IN
        )
    ).all()
    
    assert len(interactions) == 2
    messages = {i.whatsapp_message_id: i.body for i in interactions}
    assert messages["wamid_msg_1"] == "Message 1"
    assert messages["wamid_msg_2"] == "Message 2"


@pytest.mark.asyncio
async def test_whatsapp_webhook_opt_out_detection(client, db):
    """Test opt-out keyword detection sets lead.opted_out and ai_enabled"""
    workspace_id = uuid4()
    webhook_key = "test_webhook_secret_key_123"
    phone_number_id = "102345678901234"
    
    workspace = Workspace(
        id=workspace_id,
        name="Test Agency",
        key="test-agency",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": webhook_key,
            "phone_number_id": phone_number_id,
            "status": "active"
        }
    )
    db.add(workspace)
    db.commit()
    
    lead = Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        name="Test Lead",
        phone="+919876543210",
        source="whatsapp",
        ai_enabled=True,
        opted_out=False
    )
    db.add(lead)
    db.commit()
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": phone_number_id},
                    "messages": [{
                        "from": "919876543210",
                        "id": "wamid_msg_stop",
                        "text": {"body": "STOP"},
                        "timestamp": "1672531200"
                    }]
                }
            }]
        }]
    }
    
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        webhook_key.encode(),
        body,
        hashlib.sha256
    ).hexdigest()
    
    response = await client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json"
        }
    )
    
    assert response.status_code == 200
    
    db.refresh(lead)
    assert lead.opted_out is True
    assert lead.ai_enabled is False
    
    from sqlalchemy import select
    from app.models.interaction import Interaction
    
    opt_out_interaction = db.scalar(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.OPT_OUT
        )
    )
    
    assert opt_out_interaction is not None
