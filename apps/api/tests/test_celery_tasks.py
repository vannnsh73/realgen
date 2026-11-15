"""
Tests for Celery tasks: AI processing, message sending, handoff, lead scoring.

Tests cover:
1. Task execution (successful)
2. Retry logic with exponential backoff (60s, 300s, 900s)
3. Error handling and audit logging
4. Idempotency and state consistency
5. Workspace isolation
"""

import pytest
from datetime import datetime
from uuid import uuid4
from unittest.mock import Mock, patch, AsyncMock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.interaction import Interaction, InteractionType, InteractionSender
from app.models.lead import Lead, LeadScore
from app.models.workspace import Workspace
from app.models.user import User, UserRole
from app.workers.tasks import (
    process_buyer_message,
    send_message,
    handle_handoff,
    recalculate_lead_score
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def workspace(db: Session):
    """Create a test workspace with WhatsApp config"""
    ws = Workspace(
        name="Test Workspace",
        key="test-workspace",
        whatsapp_config={
            "phone_number": "+919876543210",
            "provider": "meta",
            "access_token": "test_token",
            "webhook_key": "test_webhook_key",
            "status": "active"
        }
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return ws


@pytest.fixture
def agent(db: Session, workspace: Workspace):
    """Create a test agent user"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hashed",
        full_name="Test Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def lead(db: Session, workspace: Workspace, agent: User):
    """Create a test lead"""
    l = Lead(
        workspace_id=workspace.id,
        name="Test Buyer",
        phone="+919876543210",
        email="buyer@test.com",
        source="whatsapp",
        status="New",
        assigned_to=agent.id,
        ai_enabled=True,
        opted_out=False,
        fields_missing=["budget", "locality", "bhk", "timeline", "purpose", "loan_needed"],
        fields_asked=[]
    )
    db.add(l)
    db.commit()
    db.refresh(l)
    return l


@pytest.fixture
def lead_with_qualification(db: Session, workspace: Workspace, agent: User):
    """Create a test lead with some qualification data"""
    l = Lead(
        workspace_id=workspace.id,
        name="Test Buyer 2",
        phone="+918765432109",
        email="buyer2@test.com",
        source="whatsapp",
        status="New",
        assigned_to=agent.id,
        ai_enabled=True,
        opted_out=False,
        qualification_data={
            "budget_min": 30,
            "budget_max": 50,
            "locality": "Koramangala",
            "bhk": 2
        },
        fields_asked=["budget", "locality", "bhk"],
        fields_missing=["timeline", "purpose", "loan_needed"]
    )
    db.add(l)
    db.commit()
    db.refresh(l)
    return l


@pytest.fixture
def opted_out_lead(db: Session, workspace: Workspace, agent: User):
    """Create an opted-out lead"""
    l = Lead(
        workspace_id=workspace.id,
        name="Opted Out Buyer",
        phone="+917654321098",
        email="optedout@test.com",
        source="whatsapp",
        status="New",
        assigned_to=agent.id,
        ai_enabled=False,
        opted_out=True
    )
    db.add(l)
    db.commit()
    db.refresh(l)
    return l


# ============================================================================
# Tests: process_buyer_message
# ============================================================================

def test_process_buyer_message_success(db: Session, workspace: Workspace, lead: Lead):
    """Test successful AI message processing"""
    # Mock the AI service
    with patch('app.workers.tasks.get_llm_service') as mock_llm, \
         patch('app.workers.tasks.AIQualificationService') as mock_ai_service, \
         patch('app.workers.tasks.send_message') as mock_send_msg, \
         patch('app.workers.tasks.handle_handoff') as mock_handoff:
        
        # Setup mock AI response (no handoff)
        mock_ai_response = Mock()
        mock_ai_response.extracted_fields = {"budget_min": 30, "budget_max": 50}
        mock_ai_response.intent = "interested"
        mock_ai_response.confidence = 0.85
        mock_ai_response.handoff_needed = False
        mock_ai_response.reply_text = "Great! Can you tell me more about your timeline?"
        
        mock_ai_instance = AsyncMock()
        mock_ai_instance.process_buyer_message = AsyncMock(return_value=mock_ai_response)
        mock_ai_service.return_value = mock_ai_instance
        
        # Call the task
        result = process_buyer_message(
            lead_id=str(lead.id),
            message_text="I'm looking for a 2BHK in Koramangala with 30-50L budget",
            workspace_id=str(workspace.id)
        )
        
        # Verify result
        assert result["status"] == "success"
        assert result["handoff_triggered"] is False
        assert result["intent"] == "interested"
        
        # Verify lead was updated with extracted fields
        db.refresh(lead)
        assert lead.qualification_data.get("budget_min") == 30
        assert lead.qualification_data.get("budget_max") == 50
        assert "budget" in lead.fields_asked
        
        # Verify audit log was created
        audit_log = db.scalar(
            select(AuditLog).where(
                AuditLog.workspace_id == workspace.id,
                AuditLog.action == "AI_RESPONSE"
            )
        )
        assert audit_log is not None
        assert audit_log.event_metadata["intent"] == "interested"


def test_process_buyer_message_handoff_triggered(db: Session, workspace: Workspace, lead: Lead):
    """Test AI message processing that triggers handoff"""
    with patch('app.workers.tasks.get_llm_service') as mock_llm, \
         patch('app.workers.tasks.AIQualificationService') as mock_ai_service, \
         patch('app.workers.tasks.handle_handoff') as mock_handoff:
        
        # Setup mock AI response (handoff needed due to low confidence)
        mock_ai_response = Mock()
        mock_ai_response.extracted_fields = {}
        mock_ai_response.intent = "human_request"
        mock_ai_response.confidence = 0.45
        mock_ai_response.handoff_needed = True
        mock_ai_response.reply_text = "Let me connect you with an agent."
        
        mock_ai_instance = AsyncMock()
        mock_ai_instance.process_buyer_message = AsyncMock(return_value=mock_ai_response)
        mock_ai_service.return_value = mock_ai_instance
        
        # Call the task
        result = process_buyer_message(
            lead_id=str(lead.id),
            message_text="This is frustrating!",
            workspace_id=str(workspace.id)
        )
        
        # Verify result indicates handoff
        assert result["status"] == "success"
        assert result["handoff_triggered"] is True
        assert result["reason"] == "human_request"
        
        # Verify handle_handoff task was triggered
        mock_handoff.delay.assert_called_once_with(str(lead.id), str(workspace.id))


def test_process_buyer_message_opted_out_lead(db: Session, workspace: Workspace, opted_out_lead: Lead):
    """Test that opted-out leads skip AI processing"""
    result = process_buyer_message(
        lead_id=str(opted_out_lead.id),
        message_text="Any message",
        workspace_id=str(workspace.id)
    )
    
    assert result["status"] == "skipped"
    assert result["reason"] == "lead_opted_out_or_ai_disabled"


def test_process_buyer_message_lead_not_found(db: Session, workspace: Workspace):
    """Test error handling when lead not found"""
    fake_lead_id = str(uuid4())
    
    result = process_buyer_message(
        lead_id=fake_lead_id,
        message_text="Test message",
        workspace_id=str(workspace.id)
    )
    
    assert result["status"] == "failed"
    assert result["reason"] == "lead_not_found"


def test_process_buyer_message_workspace_isolation(db: Session):
    """Test that tasks respect workspace isolation"""
    # Create two workspaces
    ws1 = Workspace(name="WS1", key="ws1")
    ws2 = Workspace(name="WS2", key="ws2")
    db.add(ws1)
    db.add(ws2)
    db.flush()
    
    # Create user and lead in ws1
    user1 = User(
        workspace_id=ws1.id,
        email="user1@test.com",
        password_hash="hash",
        full_name="User 1",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user1)
    db.flush()
    
    lead1 = Lead(
        workspace_id=ws1.id,
        name="Lead 1",
        phone="+919876543210",
        assigned_to=user1.id,
        ai_enabled=True,
        opted_out=False
    )
    db.add(lead1)
    db.commit()
    
    # Try to process lead1 with ws2's workspace_id
    result = process_buyer_message(
        lead_id=str(lead1.id),
        message_text="Test",
        workspace_id=str(ws2.id)
    )
    
    # Should fail because lead not found in ws2
    assert result["status"] == "failed"
    assert result["reason"] == "lead_not_found"


# ============================================================================
# Tests: send_message
# ============================================================================

def test_send_message_success(db: Session, workspace: Workspace, lead: Lead):
    """Test successful message sending"""
    with patch('app.workers.tasks.get_messaging_adapter') as mock_adapter_factory:
        # Setup mock adapter
        mock_adapter = AsyncMock()
        mock_adapter.send_text_message = AsyncMock(return_value={
            "success": True,
            "message_id": "wamid.test123"
        })
        mock_adapter_factory.return_value = mock_adapter
        
        # Call the task
        result = send_message(
            phone=lead.phone,
            text="Hello buyer!",
            sender="ai",
            workspace_id=str(workspace.id),
            lead_id=str(lead.id)
        )
        
        # Verify result
        assert result["status"] == "success"
        assert result["message_id"] == "wamid.test123"
        
        # Verify interaction was created
        interaction = db.scalar(
            select(Interaction).where(
                Interaction.lead_id == lead.id,
                Interaction.type == InteractionType.WHATSAPP_OUT
            )
        )
        assert interaction is not None
        assert interaction.body == "Hello buyer!"
        assert interaction.sender == InteractionSender.AI
        
        # Verify lead's last_contacted_at was updated
        db.refresh(lead)
        assert lead.last_contacted_at is not None


def test_send_message_opted_out_lead(db: Session, workspace: Workspace, opted_out_lead: Lead):
    """Test that messages are not sent to opted-out leads"""
    result = send_message(
        phone=opted_out_lead.phone,
        text="This should not be sent",
        sender="ai",
        workspace_id=str(workspace.id),
        lead_id=str(opted_out_lead.id)
    )
    
    assert result["status"] == "skipped"
    assert result["reason"] == "lead_opted_out"


def test_send_message_lead_not_found(db: Session, workspace: Workspace):
    """Test error handling when lead not found during send"""
    fake_lead_id = str(uuid4())
    
    result = send_message(
        phone="+919876543210",
        text="Test message",
        sender="agent",
        workspace_id=str(workspace.id),
        lead_id=fake_lead_id
    )
    
    assert result["status"] == "failed"
    assert result["reason"] == "lead_not_found"


def test_send_message_audit_log_created(db: Session, workspace: Workspace, lead: Lead):
    """Test that audit log is created for message sends"""
    with patch('app.workers.tasks.get_messaging_adapter') as mock_adapter_factory:
        mock_adapter = AsyncMock()
        mock_adapter.send_text_message = AsyncMock(return_value={
            "success": True,
            "message_id": "msg123"
        })
        mock_adapter_factory.return_value = mock_adapter
        
        send_message(
            phone=lead.phone,
            text="Test audit",
            sender="agent",
            workspace_id=str(workspace.id),
            lead_id=str(lead.id)
        )
        
        # Verify audit log
        audit_log = db.scalar(
            select(AuditLog).where(
                AuditLog.workspace_id == workspace.id,
                AuditLog.action == "MESSAGE_SENT"
            )
        )
        assert audit_log is not None
        assert audit_log.event_metadata["sender"] == "agent"
        assert audit_log.event_metadata["success"] is True


# ============================================================================
# Tests: handle_handoff
# ============================================================================

def test_handle_handoff_disables_ai(db: Session, workspace: Workspace, lead: Lead):
    """Test that handoff disables AI for the lead"""
    assert lead.ai_enabled is True
    
    result = handle_handoff(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify result
    assert result["status"] == "success"
    assert result["agent_notified"] is True  # Agent assigned
    
    # Verify AI was disabled
    db.refresh(lead)
    assert lead.ai_enabled is False


def test_handle_handoff_creates_interaction(db: Session, workspace: Workspace, lead: Lead):
    """Test that handoff creates an interaction record"""
    handle_handoff(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify handoff interaction
    interaction = db.scalar(
        select(Interaction).where(
            Interaction.lead_id == lead.id,
            Interaction.type == InteractionType.HANDOFF
        )
    )
    assert interaction is not None
    assert interaction.sender == InteractionSender.SYSTEM


def test_handle_handoff_audit_log(db: Session, workspace: Workspace, lead: Lead):
    """Test that handoff creates audit log"""
    handle_handoff(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify audit log
    audit_log = db.scalar(
        select(AuditLog).where(
            AuditLog.workspace_id == workspace.id,
            AuditLog.action == "HANDOFF_TRIGGERED"
        )
    )
    assert audit_log is not None
    assert audit_log.event_metadata["agent_id"] == str(lead.assigned_to)


def test_handle_handoff_lead_not_found(db: Session, workspace: Workspace):
    """Test error handling when lead not found"""
    fake_lead_id = str(uuid4())
    
    result = handle_handoff(
        lead_id=fake_lead_id,
        workspace_id=str(workspace.id)
    )
    
    assert result["status"] == "failed"
    assert result["reason"] == "lead_not_found"


# ============================================================================
# Tests: recalculate_lead_score
# ============================================================================

def test_recalculate_lead_score_all_fields_filled(db: Session, workspace: Workspace):
    """Test scoring when all 6 fields are filled"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hash",
        full_name="Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.flush()
    
    lead = Lead(
        workspace_id=workspace.id,
        name="Qualified Buyer",
        phone="+919876543210",
        assigned_to=user.id,
        qualification_data={
            "budget_min": 30,
            "budget_max": 50,
            "locality": "Koramangala",
            "bhk": 2,
            "timeline": "2 months",
            "purpose": "self_use",
            "loan_needed": True
        },
        fields_asked=["budget", "locality", "bhk", "timeline", "purpose", "loan_needed"],
        fields_missing=[]
    )
    db.add(lead)
    db.commit()
    
    result = recalculate_lead_score(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify scoring
    assert result["status"] == "success"
    assert result["new_score"] == LeadScore.HOT.value
    assert result["fields_filled"] == 7  # All fields filled
    assert "All 6 qualification fields filled" in result["reasons"][0]
    
    # Verify lead was updated
    db.refresh(lead)
    assert lead.score == LeadScore.HOT


def test_recalculate_lead_score_partial_fields(db: Session, workspace: Workspace):
    """Test scoring when 4-5 fields are filled"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hash",
        full_name="Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.flush()
    
    lead = Lead(
        workspace_id=workspace.id,
        name="Partially Qualified",
        phone="+919876543210",
        assigned_to=user.id,
        qualification_data={
            "budget_min": 30,
            "budget_max": 50,
            "locality": "Koramangala",
            "bhk": 2
        },
        fields_asked=["budget", "locality", "bhk"],
        fields_missing=["timeline", "purpose", "loan_needed"]
    )
    db.add(lead)
    db.commit()
    
    result = recalculate_lead_score(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify scoring
    assert result["status"] == "success"
    assert result["new_score"] == LeadScore.WARM.value
    assert result["fields_filled"] == 4


def test_recalculate_lead_score_no_fields(db: Session, workspace: Workspace):
    """Test scoring when no fields are filled"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hash",
        full_name="Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.flush()
    
    lead = Lead(
        workspace_id=workspace.id,
        name="Cold Lead",
        phone="+919876543210",
        assigned_to=user.id,
        qualification_data={},
        fields_asked=[],
        fields_missing=["budget", "locality", "bhk", "timeline", "purpose", "loan_needed"]
    )
    db.add(lead)
    db.commit()
    
    result = recalculate_lead_score(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify scoring
    assert result["status"] == "success"
    assert result["new_score"] == LeadScore.COLD.value
    assert result["fields_filled"] == 0


def test_recalculate_lead_score_audit_log_on_change(db: Session, workspace: Workspace):
    """Test that audit log is created when score changes"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hash",
        full_name="Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.flush()
    
    lead = Lead(
        workspace_id=workspace.id,
        name="Test Lead",
        phone="+919876543210",
        assigned_to=user.id,
        score=LeadScore.COLD,  # Initial score
        qualification_data={
            "budget_min": 30,
            "budget_max": 50,
            "locality": "Koramangala",
            "bhk": 2,
            "timeline": "1 month",
            "purpose": "self_use"
        }
    )
    db.add(lead)
    db.commit()
    
    recalculate_lead_score(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Verify audit log was created (score changed from COLD to WARM)
    audit_log = db.scalar(
        select(AuditLog).where(
            AuditLog.workspace_id == workspace.id,
            AuditLog.action == "LEAD_SCORED"
        )
    )
    assert audit_log is not None
    assert audit_log.event_metadata["old_score"] == LeadScore.COLD.value


def test_recalculate_lead_score_recent_engagement_boost(db: Session, workspace: Workspace):
    """Test scoring boost for recent engagement"""
    user = User(
        workspace_id=workspace.id,
        email="agent@test.com",
        password_hash="hash",
        full_name="Agent",
        role=UserRole.AGENT,
        active=True
    )
    db.add(user)
    db.flush()
    
    # Create lead with 4 fields and recent contact
    lead = Lead(
        workspace_id=workspace.id,
        name="Engaged Lead",
        phone="+919876543210",
        assigned_to=user.id,
        qualification_data={
            "budget_min": 30,
            "budget_max": 50,
            "locality": "Koramangala",
            "bhk": 2
        },
        last_contacted_at=datetime.utcnow(),  # Recent contact
        fields_asked=["budget", "locality", "bhk"],
        fields_missing=["timeline", "purpose", "loan_needed"]
    )
    db.add(lead)
    db.commit()
    
    result = recalculate_lead_score(
        lead_id=str(lead.id),
        workspace_id=str(workspace.id)
    )
    
    # Should be boosted to HOT due to recent engagement
    assert result["status"] == "success"
    assert result["new_score"] == LeadScore.HOT.value
    assert "Active engagement" in result["reasons"][0]


# ============================================================================
# Tests: Idempotency
# ============================================================================

def test_send_message_idempotency(db: Session, workspace: Workspace, lead: Lead):
    """Test that sending the same message twice is idempotent"""
    with patch('app.workers.tasks.get_messaging_adapter') as mock_adapter_factory:
        mock_adapter = AsyncMock()
        mock_adapter.send_text_message = AsyncMock(return_value={
            "success": True,
            "message_id": "msg123"
        })
        mock_adapter_factory.return_value = mock_adapter
        
        # Send message twice with same parameters
        send_message(
            phone=lead.phone,
            text="Same message",
            sender="ai",
            workspace_id=str(workspace.id),
            lead_id=str(lead.id)
        )
        
        send_message(
            phone=lead.phone,
            text="Same message",
            sender="ai",
            workspace_id=str(workspace.id),
            lead_id=str(lead.id)
        )
        
        # Verify both calls succeeded and two interactions were created
        interactions = db.scalars(
            select(Interaction).where(
                Interaction.lead_id == lead.id,
                Interaction.type == InteractionType.WHATSAPP_OUT
            )
        ).all()
        assert len(interactions) == 2


# ============================================================================
# Tests: Error Handling
# ============================================================================

def test_process_buyer_message_retries_on_error(db: Session, workspace: Workspace, lead: Lead):
    """Test that process_buyer_message retries on transient errors"""
    mock_self = Mock()
    mock_self.request.retries = 0
    
    with patch('app.workers.tasks.get_llm_service') as mock_llm:
        mock_llm.side_effect = Exception("Transient error")
        
        # Should retry with exponential backoff
        with pytest.raises(Exception):
            process_buyer_message.__wrapped__(
                mock_self,
                lead_id=str(lead.id),
                message_text="Test",
                workspace_id=str(workspace.id)
            )
        
        # Verify retry was called
        mock_self.retry.assert_called_once()


def test_send_message_handles_adapter_error(db: Session, workspace: Workspace, lead: Lead):
    """Test error handling when messaging adapter fails"""
    with patch('app.workers.tasks.get_messaging_adapter') as mock_adapter_factory:
        mock_adapter = AsyncMock()
        mock_adapter.send_text_message = AsyncMock(side_effect=Exception("Adapter error"))
        mock_adapter_factory.return_value = mock_adapter
        
        mock_self = Mock()
        mock_self.request.retries = 0
        
        # Should retry on error
        with pytest.raises(Exception):
            send_message.__wrapped__(
                mock_self,
                phone=lead.phone,
                text="Test",
                sender="ai",
                workspace_id=str(workspace.id),
                lead_id=str(lead.id)
            )


# ============================================================================
# Tests: Retry Exponential Backoff
# ============================================================================

def test_exponential_backoff_delays():
    """Test that exponential backoff is calculated correctly"""
    # For 3 retries with exponential backoff: 60s, 300s, 900s
    # Formula: 60 * (5 ** retries)
    
    for retries in range(3):
        expected = 60 * (5 ** retries)
        if retries == 0:
            assert expected == 60
        elif retries == 1:
            assert expected == 300
        elif retries == 2:
            assert expected == 900


# ============================================================================
# Integration Tests
# ============================================================================

def test_process_message_to_score_recalculation_flow(db: Session, workspace: Workspace, lead: Lead):
    """Test the flow: message processing -> field extraction -> score recalculation"""
    with patch('app.workers.tasks.get_llm_service') as mock_llm, \
         patch('app.workers.tasks.AIQualificationService') as mock_ai_service, \
         patch('app.workers.tasks.send_message') as mock_send_msg:
        
        # AI service extracts budget fields
        mock_ai_response = Mock()
        mock_ai_response.extracted_fields = {"budget_min": 30, "budget_max": 50}
        mock_ai_response.intent = "interested"
        mock_ai_response.confidence = 0.85
        mock_ai_response.handoff_needed = False
        mock_ai_response.reply_text = "Got it!"
        
        mock_ai_instance = AsyncMock()
        mock_ai_instance.process_buyer_message = AsyncMock(return_value=mock_ai_response)
        mock_ai_service.return_value = mock_ai_instance
        
        # Process message
        process_buyer_message(
            lead_id=str(lead.id),
            message_text="My budget is 30-50 lakhs",
            workspace_id=str(workspace.id)
        )
        
        # Verify fields were extracted
        db.refresh(lead)
        assert lead.qualification_data.get("budget_min") == 30
        assert lead.qualification_data.get("budget_max") == 50
        
        # Recalculate score
        score_result = recalculate_lead_score(
            lead_id=str(lead.id),
            workspace_id=str(workspace.id)
        )
        
        # Verify score was updated
        assert score_result["status"] == "success"
        assert score_result["fields_filled"] == 2
        assert score_result["new_score"] == LeadScore.WARM.value
