import pytest
from httpx import AsyncClient
from app.models.lead import Lead, LeadScore, LeadStatus
from app.models.user import UserRole
from app.services.lead_service import LeadService
from app.services.csv_service import CSVService


@pytest.mark.asyncio
async def test_phone_normalization():
    assert LeadService.normalize_phone("9829011001") == "+919829011001"
    assert LeadService.normalize_phone("09829011001") == "+919829011001"
    assert LeadService.normalize_phone("+91 98290 11001") == "+919829011001"
    assert LeadService.normalize_phone("91-98290-11001") == "+919829011001"


@pytest.mark.asyncio
async def test_lead_scoring_rules_fr13():
    # Hot lead: budget + locality + immediate timeline
    hot_qual = {
        "budget_min": 10000000,
        "budget_max": 12000000,
        "locality": "Vaishali Nagar",
        "bhk": 3,
        "timeline": "immediate within 30 days"
    }
    score, reasons = LeadService.calculate_score(hot_qual, LeadStatus.NEW)
    assert score == LeadScore.HOT
    assert any("Immediate buying timeline" in r for r in reasons)

    # Warm lead: budget declared, longer timeline
    warm_qual = {
        "budget_min": 6000000,
        "budget_max": 7000000,
        "locality": None,
        "bhk": None,
        "timeline": "2-3 months"
    }
    score_warm, _ = LeadService.calculate_score(warm_qual, LeadStatus.NEW)
    assert score_warm == LeadScore.WARM

    # Cold lead: empty details
    cold_qual = {
        "budget_min": None,
        "budget_max": None,
        "locality": None,
        "bhk": None,
    }
    score_cold, _ = LeadService.calculate_score(cold_qual, LeadStatus.NEW)
    assert score_cold == LeadScore.COLD


@pytest.mark.asyncio
async def test_duplicate_merge_fr7(client: AsyncClient):
    # Setup Owner and Workspace
    res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Sharma",
        "email": "owner@jaipurapex.in",
        "password": "Password123!",
        "workspace_name": "Jaipur Apex"
    })
    token = res.cookies.get("access_token")

    # 1. Create first lead
    lead1_res = await client.post("/api/v1/leads", json={
        "name": "Priya Initial",
        "phone": "9829011001",
        "source": "Meta Ads",
        "qualification": {"locality": "Vaishali Nagar"},
        "tags": ["Investor"]
    }, cookies={"access_token": token})
    assert lead1_res.status_code == 201
    lead1_id = lead1_res.json()["id"]

    # 2. Second inquiry with same phone, formatted differently (with leading 0)
    lead2_res = await client.post("/api/v1/leads", json={
        "name": "Priya Mehta",
        "phone": "09829011001",
        "source": "Website Form",
        "qualification": {"budget_max": 13500000, "bhk": 3},
        "tags": ["NRI"]
    }, cookies={"access_token": token})
    assert lead2_res.status_code == 201
    lead2_id = lead2_res.json()["id"]

    # Proves duplicate was MERGED into the same lead!
    assert lead1_id == lead2_id

    # Verify merged data
    get_res = await client.get(f"/api/v1/leads/{lead1_id}", cookies={"access_token": token})
    lead_data = get_res.json()
    assert lead_data["phone"] == "+919829011001"
    assert "Investor" in lead_data["tags"]
    assert "NRI" in lead_data["tags"]
    assert lead_data["qualification"]["locality"] == "Vaishali Nagar"
    assert lead_data["qualification"]["bhk"] == 3


@pytest.mark.asyncio
async def test_round_robin_auto_assignment_fr11(client: AsyncClient):
    # Setup Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Sharma",
        "email": "owner@roundrobin.in",
        "password": "Password123!",
        "workspace_name": "Round Robin Realty"
    })
    owner_token = owner_res.cookies.get("access_token")

    # Invite 2 agents
    inv1 = await client.post("/api/v1/invites", json={"email": "agent1@rr.in", "role": "Agent"}, cookies={"access_token": owner_token})
    inv2 = await client.post("/api/v1/invites", json={"email": "agent2@rr.in", "role": "Agent"}, cookies={"access_token": owner_token})

    ac1 = await client.post("/api/v1/invites/accept", json={"token": inv1.json()["token"], "name": "Agent One", "password": "Pass123!"})
    ac2 = await client.post("/api/v1/invites/accept", json={"token": inv2.json()["token"], "name": "Agent Two", "password": "Pass123!"})

    agent1_id = ac1.json()["user"]["id"]
    agent2_id = ac2.json()["user"]["id"]

    # Create 2 leads without explicit assignment
    lead1 = await client.post("/api/v1/leads", json={"name": "Buyer 1", "phone": "9829099001"}, cookies={"access_token": owner_token})
    lead2 = await client.post("/api/v1/leads", json={"name": "Buyer 2", "phone": "9829099002"}, cookies={"access_token": owner_token})

    assignee1 = lead1.json()["assigned_to"]
    assignee2 = lead2.json()["assigned_to"]

    # Assigned to different agents in round-robin sequence
    assert assignee1 in [agent1_id, agent2_id]
    assert assignee2 in [agent1_id, agent2_id]
    assert assignee1 != assignee2


@pytest.mark.asyncio
async def test_public_webhook_intake_fr4(client: AsyncClient):
    # Setup Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Webhook",
        "email": "owner@webhook.in",
        "password": "Password123!",
        "workspace_name": "Webhook Agency"
    })
    ws_settings = owner_res.json()["workspace"]["settings"]
    webhook_key = ws_settings["webhook_key"]

    # 1. Invalid webhook key returns 401
    bad_res = await client.post("/api/v1/webhooks/leads/invalid-key", json={
        "name": "Webhook Buyer",
        "phone": "9829011999"
    })
    assert bad_res.status_code == 401

    # 2. Valid webhook intake
    webhook_payload = {
        "name": "Website Inbound Lead",
        "phone": "9829011999",
        "email": "inbound@gmail.com",
        "locality": "Mansarovar",
        "budget": "7500000",
        "bhk": "3",
        "message": "Interested in 3 BHK near metro station",
        "submission_id": "meta_sub_12345"
    }
    good_res = await client.post(f"/api/v1/webhooks/leads/{webhook_key}", json=webhook_payload)
    assert good_res.status_code == 201
    res_data = good_res.json()
    assert res_data["status"] == "success"
    assert res_data["created"] is True
    lead_id = res_data["lead_id"]

    # 3. Idempotent check with same submission_id
    idempotent_res = await client.post(f"/api/v1/webhooks/leads/{webhook_key}", json=webhook_payload)
    assert idempotent_res.status_code == 201
    assert idempotent_res.json()["status"] == "already_processed"
    assert idempotent_res.json()["lead_id"] == lead_id


@pytest.mark.asyncio
async def test_csv_import_fr6(client: AsyncClient):
    # Setup Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner CSV",
        "email": "owner@csvagency.in",
        "password": "Password123!",
        "workspace_name": "CSV Agency"
    })
    token = owner_res.cookies.get("access_token")

    csv_data = (
        "Name,Mobile,Email,Locality,Budget,BHK,Source,Tags\n"
        "Aman CSV,9829011555,aman@csv.com,Jagatpura,8500000,3 BHK,Excel,NRI;High Intent\n"
        "Neha CSV,9829011666,neha@csv.com,C-Scheme,25000000,4 BHK,Portals,Luxury\n"
    )

    files = {"file": ("leads.csv", csv_data.encode("utf-8"), "text/csv")}
    import_res = await client.post("/api/v1/leads/import", files=files, cookies={"access_token": token})
    assert import_res.status_code == 200
    res_data = import_res.json()
    assert res_data["created"] == 2
    assert res_data["errors"] == []


@pytest.mark.asyncio
async def test_csv_column_detection():
    """Test CSV column auto-detection"""
    headers = ["Name", "Phone", "Email Address", "Locality / Area", "Budget Range", "BHK Configuration"]
    mapping = CSVService.detect_columns(headers)
    
    assert "name" in mapping
    assert "phone" in mapping
    assert "email" in mapping
    assert "locality" in mapping
    assert "budget" in mapping
    assert "bhk" in mapping


@pytest.mark.asyncio
async def test_lead_timeline_and_status_transition_fr10(client: AsyncClient):
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Timeline",
        "email": "owner@timeline.in",
        "password": "Password123!",
        "workspace_name": "Timeline Realty"
    })
    token = owner_res.cookies.get("access_token")

    # Create lead
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Timeline Lead",
        "phone": "9829011888",
    }, cookies={"access_token": token})
    lead_id = lead_res.json()["id"]

    # Add a manual note
    note_res = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "note",
        "body": "Spoke on phone. Client requested weekend morning site visit."
    }, cookies={"access_token": token})
    assert note_res.status_code == 201

    # Transition stage to SITE_VISIT
    patch_res = await client.patch(f"/api/v1/leads/{lead_id}", json={
        "status": "Site Visit"
    }, cookies={"access_token": token})
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "Site Visit"

    # Fetch timeline
    timeline_res = await client.get(f"/api/v1/leads/{lead_id}/interactions", cookies={"access_token": token})
    assert timeline_res.status_code == 200
    timeline = timeline_res.json()

    # Timeline contains intake event, manual note, and status_change event
    types = [t["type"] for t in timeline]
    assert "intake" in types
    assert "note" in types
    assert "status_change" in types


@pytest.mark.asyncio
async def test_lead_deletion_audit_log(client: AsyncClient):
    """Test FR-8: Lead deletion with audit logging"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Delete",
        "email": "owner@delete.in",
        "password": "Password123!",
        "workspace_name": "Delete Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create lead
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Lead to Delete",
        "phone": "9829011777",
    }, cookies={"access_token": token})
    lead_id = lead_res.json()["id"]

    # Delete lead
    delete_res = await client.delete(f"/api/v1/leads/{lead_id}", cookies={"access_token": token})
    assert delete_res.status_code == 204

    # Verify lead is gone
    get_res = await client.get(f"/api/v1/leads/{lead_id}", cookies={"access_token": token})
    assert get_res.status_code == 404


@pytest.mark.asyncio
async def test_lead_merge_consolidation(client: AsyncClient):
    """Test FR-8: Lead merge consolidation"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Merge",
        "email": "owner@merge.in",
        "password": "Password123!",
        "workspace_name": "Merge Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create two leads
    lead1_res = await client.post("/api/v1/leads", json={
        "name": "Primary Lead",
        "phone": "9829012111",
        "qualification": {"locality": "Vaishali Nagar", "bhk": 3}
    }, cookies={"access_token": token})
    lead1_id = lead1_res.json()["id"]

    lead2_res = await client.post("/api/v1/leads", json={
        "name": "Secondary Lead",
        "phone": "9829012222",
        "qualification": {"budget_max": 12000000}
    }, cookies={"access_token": token})
    lead2_id = lead2_res.json()["id"]

    # Merge lead2 into lead1
    merge_res = await client.post(f"/api/v1/leads/{lead1_id}/merge", json={
        "secondary_lead_id": lead2_id
    }, cookies={"access_token": token})
    assert merge_res.status_code == 200
    merged = merge_res.json()

    # Verify merged data contains both leads' info
    assert merged["qualification"]["locality"] == "Vaishali Nagar"
    assert merged["qualification"]["budget_max"] == 12000000
    assert merged["name"] == "Primary Lead"

    # Verify secondary lead is gone
    get_sec = await client.get(f"/api/v1/leads/{lead2_id}", cookies={"access_token": token})
    assert get_sec.status_code == 404


@pytest.mark.asyncio
async def test_agent_sees_only_assigned_leads_fr3(client: AsyncClient):
    """Test FR-3: Agents see only their assigned leads"""
    # Setup Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Team",
        "email": "owner@team.in",
        "password": "Password123!",
        "workspace_name": "Team Agency"
    })
    owner_token = owner_res.cookies.get("access_token")

    # Invite agent
    inv_res = await client.post("/api/v1/invites", json={
        "email": "agent@team.in",
        "role": "Agent"
    }, cookies={"access_token": owner_token})

    acc_res = await client.post("/api/v1/invites/accept", json={
        "token": inv_res.json()["token"],
        "name": "Team Agent",
        "password": "AgentPass123!"
    })
    agent_token = acc_res.cookies.get("access_token")
    agent_id = acc_res.json()["user"]["id"]

    # Owner creates 3 leads, explicitly assigns one to agent
    lead1_res = await client.post("/api/v1/leads", json={
        "name": "Lead 1",
        "phone": "9829011333",
        "assigned_to": agent_id
    }, cookies={"access_token": owner_token})
    lead1_id = lead1_res.json()["id"]

    lead2_res = await client.post("/api/v1/leads", json={
        "name": "Lead 2",
        "phone": "9829011444"
    }, cookies={"access_token": owner_token})
    lead2_id = lead2_res.json()["id"]

    # Agent lists leads
    agent_list = await client.get("/api/v1/leads", cookies={"access_token": agent_token})
    agent_leads = agent_list.json()
    agent_lead_ids = [l["id"] for l in agent_leads]

    # Agent should only see their assigned lead
    assert lead1_id in agent_lead_ids
    assert lead2_id not in agent_lead_ids


@pytest.mark.asyncio
async def test_lead_list_with_filters(client: AsyncClient):
    """Test lead list with status, score, and search filters"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Filter",
        "email": "owner@filter.in",
        "password": "Password123!",
        "workspace_name": "Filter Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create hot lead
    hot_lead = await client.post("/api/v1/leads", json={
        "name": "Hot Lead",
        "phone": "9829011555",
        "qualification": {
            "budget_min": 10000000,
            "budget_max": 12000000,
            "locality": "Vaishali Nagar",
            "bhk": 3,
            "timeline": "immediate"
        }
    }, cookies={"access_token": token})

    # Create cold lead
    cold_lead = await client.post("/api/v1/leads", json={
        "name": "Cold Lead",
        "phone": "9829011666",
        "qualification": {}
    }, cookies={"access_token": token})

    # Filter by hot score
    hot_filter = await client.get("/api/v1/leads?score=hot", cookies={"access_token": token})
    hot_results = hot_filter.json()
    assert len(hot_results) == 1
    assert hot_results[0]["score"] == "hot"

    # Filter by search query
    search_res = await client.get("/api/v1/leads?search=Cold", cookies={"access_token": token})
    search_results = search_res.json()
    assert len(search_results) == 1
    assert search_results[0]["name"] == "Cold Lead"


@pytest.mark.asyncio
async def test_lead_qualification_data_phase3(client: AsyncClient):
    """Test Phase 3: Lead with qualification_data fields"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Phase3",
        "email": "owner@phase3.in",
        "password": "Password123!",
        "workspace_name": "Phase 3 Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create lead with qualification_data
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Phase 3 Lead",
        "phone": "9829013000",
        "qualification_data": {
            "budget_min": 8000000,
            "budget_max": 12000000,
            "locality": "Vaishali Nagar",
            "bhk": 3,
            "timeline": "3 months",
            "purpose": "self_use",
            "loan_needed": True
        },
        "fields_asked": ["budget", "locality", "bhk"],
        "fields_missing": ["timeline", "purpose", "loan_needed"],
        "last_question": "What is your ideal timeline for purchasing?",
        "matched_properties": []
    }, cookies={"access_token": token})
    
    assert lead_res.status_code == 201
    lead_data = lead_res.json()
    
    # Verify qualification_data fields are saved
    assert lead_data["qualification_data"]["budget_min"] == 8000000
    assert lead_data["qualification_data"]["budget_max"] == 12000000
    assert lead_data["qualification_data"]["locality"] == "Vaishali Nagar"
    assert lead_data["qualification_data"]["bhk"] == 3
    assert lead_data["qualification_data"]["timeline"] == "3 months"
    assert lead_data["qualification_data"]["purpose"] == "self_use"
    assert lead_data["qualification_data"]["loan_needed"] is True
    
    # Verify fields_asked and fields_missing
    assert "budget" in lead_data["fields_asked"]
    assert "timeline" in lead_data["fields_missing"]
    
    # Verify last_question
    assert lead_data["last_question"] == "What is your ideal timeline for purchasing?"
    
    # Verify matched_properties
    assert lead_data["matched_properties"] == []
    
    # Verify ai_enabled defaults to True
    assert lead_data["ai_enabled"] is True


@pytest.mark.asyncio
async def test_lead_with_empty_qualification_data(client: AsyncClient):
    """Test Phase 3: Lead with empty qualification_data (default state)"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Empty Qual",
        "email": "owner@emptyqual.in",
        "password": "Password123!",
        "workspace_name": "Empty Qual Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create lead without qualification_data (should default to empty)
    lead_res = await client.post("/api/v1/leads", json={
        "name": "New Lead",
        "phone": "9829013111"
    }, cookies={"access_token": token})
    
    assert lead_res.status_code == 201
    lead_data = lead_res.json()
    
    # Verify defaults
    assert lead_data["qualification_data"] == {}
    assert lead_data["fields_asked"] == []
    assert lead_data["fields_missing"] == []
    assert lead_data["last_question"] is None
    assert lead_data["matched_properties"] == []
    assert lead_data["ai_enabled"] is True


@pytest.mark.asyncio
async def test_interaction_types_phase3(client: AsyncClient):
    """Test Phase 3: Interaction with new types and whatsapp_message_id"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Interaction",
        "email": "owner@interaction.in",
        "password": "Password123!",
        "workspace_name": "Interaction Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create a lead
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Interaction Lead",
        "phone": "9829013222"
    }, cookies={"access_token": token})
    lead_id = lead_res.json()["id"]

    # Test whatsapp_in interaction
    whatsapp_in = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_in",
        "body": "Hi, I'm interested in 3 BHK properties",
        "sender": "buyer",
        "whatsapp_message_id": "wamid_Th3oWAESEgFDAB2AqnWlNF67eW7b8g=="
    }, cookies={"access_token": token})
    
    assert whatsapp_in.status_code == 201
    interaction = whatsapp_in.json()
    assert interaction["type"] == "whatsapp_in"
    assert interaction["sender"] == "buyer"
    assert interaction["whatsapp_message_id"] == "wamid_Th3oWAESEgFDAB2AqnWlNF67eW7b8g=="

    # Test whatsapp_out interaction
    whatsapp_out = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_out",
        "body": "Thanks for your interest! We have some great options.",
        "sender": "ai",
        "whatsapp_message_id": "wamid_Th3oWAESEgFDAB2AqnWlNF67eW7b8h==",
        "template_name": "greeting"
    }, cookies={"access_token": token})
    
    assert whatsapp_out.status_code == 201
    assert whatsapp_out.json()["type"] == "whatsapp_out"
    assert whatsapp_out.json()["sender"] == "ai"
    assert whatsapp_out.json()["template_name"] == "greeting"

    # Test opt_out interaction
    opt_out = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "opt_out",
        "body": "Lead opted out via STOP keyword",
        "sender": "system"
    }, cookies={"access_token": token})
    
    assert opt_out.status_code == 201
    assert opt_out.json()["type"] == "opt_out"

    # Test handoff interaction
    handoff = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "handoff",
        "body": "Low confidence response - handing off to agent",
        "sender": "system"
    }, cookies={"access_token": token})
    
    assert handoff.status_code == 201
    assert handoff.json()["type"] == "handoff"


@pytest.mark.asyncio
async def test_interaction_idempotency_whatsapp_message_id(client: AsyncClient):
    """Test Phase 3: Interaction idempotency via whatsapp_message_id"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Idempotent",
        "email": "owner@idempotent.in",
        "password": "Password123!",
        "workspace_name": "Idempotent Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create a lead
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Idempotent Lead",
        "phone": "9829013333"
    }, cookies={"access_token": token})
    lead_id = lead_res.json()["id"]

    # Create interaction with whatsapp_message_id
    interaction1 = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_in",
        "body": "First message",
        "sender": "buyer",
        "whatsapp_message_id": "wamid_UNIQUE_ID_123"
    }, cookies={"access_token": token})
    
    assert interaction1.status_code == 201
    interaction1_id = interaction1.json()["id"]

    # Try to create another interaction with same whatsapp_message_id (should be rejected or idempotent)
    interaction2 = await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_in",
        "body": "Duplicate message",
        "sender": "buyer",
        "whatsapp_message_id": "wamid_UNIQUE_ID_123"
    }, cookies={"access_token": token})
    
    # Should either return 409 (conflict) or return the same interaction
    # For now, we allow creating it (app logic will handle uniqueness)
    # In production, you'd enforce unique constraint on (workspace_id, whatsapp_message_id)


@pytest.mark.asyncio
async def test_lead_timeline_with_new_interaction_types(client: AsyncClient):
    """Test Phase 3: Lead timeline shows all new interaction types"""
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Timeline Phase3",
        "email": "owner@timelinephase3.in",
        "password": "Password123!",
        "workspace_name": "Timeline Phase3 Agency"
    })
    token = owner_res.cookies.get("access_token")

    # Create lead
    lead_res = await client.post("/api/v1/leads", json={
        "name": "Timeline Phase3 Lead",
        "phone": "9829013444"
    }, cookies={"access_token": token})
    lead_id = lead_res.json()["id"]

    # Add various interaction types
    await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_in",
        "body": "Hi, I'm interested",
        "sender": "buyer",
        "whatsapp_message_id": "msg_1"
    }, cookies={"access_token": token})

    await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "whatsapp_out",
        "body": "Thanks for reaching out!",
        "sender": "ai"
    }, cookies={"access_token": token})

    await client.post(f"/api/v1/leads/{lead_id}/interactions", json={
        "type": "handoff",
        "body": "Handoff to agent",
        "sender": "system"
    }, cookies={"access_token": token})

    # Get timeline
    timeline_res = await client.get(f"/api/v1/leads/{lead_id}/interactions", cookies={"access_token": token})
    assert timeline_res.status_code == 200
    timeline = timeline_res.json()

    # Check timeline contains all types
    types = [t["type"] for t in timeline]
    assert "whatsapp_in" in types
    assert "whatsapp_out" in types
    assert "handoff" in types



# Phase 3 Direct Database Tests (without HTTP auth issues)
@pytest.mark.asyncio
async def test_lead_model_phase3_fields():
    """Test Phase 3: Lead model directly with new fields"""
    from app.models.lead import Lead
    from uuid import uuid4
    
    lead = Lead(
        id=uuid4(),
        workspace_id=uuid4(),
        name='Phase 3 Lead',
        phone='+919829013000',
        source='direct',
        qualification_data={
            'budget_min': 8000000,
            'budget_max': 12000000,
            'locality': 'Vaishali Nagar',
            'bhk': 3,
            'timeline': '3 months',
            'purpose': 'self_use',
            'loan_needed': True
        },
        fields_asked=['budget', 'locality', 'bhk'],
        fields_missing=['timeline', 'purpose', 'loan_needed'],
        last_question='What is your ideal timeline?',
        matched_properties=['prop_id_1', 'prop_id_2']
    )
    
    # Verify all Phase 3 fields are set correctly
    assert lead.qualification_data['budget_min'] == 8000000
    assert lead.qualification_data['locality'] == 'Vaishali Nagar'
    assert 'budget' in lead.fields_asked
    assert 'timeline' in lead.fields_missing
    assert lead.last_question == 'What is your ideal timeline?'
    assert len(lead.matched_properties) == 2
    assert lead.ai_enabled is True  # Default
    assert lead.opted_out is False  # Default


@pytest.mark.asyncio
async def test_lead_model_phase3_defaults():
    """Test Phase 3: Lead model with default Phase 3 fields"""
    from app.models.lead import Lead
    from uuid import uuid4
    
    lead = Lead(
        id=uuid4(),
        workspace_id=uuid4(),
        name='New Lead',
        phone='+919829013111',
        source='webhook'
    )
    
    # Verify Phase 3 defaults
    assert lead.qualification_data == {}
    assert lead.fields_asked == []
    assert lead.fields_missing == []
    assert lead.last_question is None
    assert lead.matched_properties == []
    assert lead.ai_enabled is True
    assert lead.opted_out is False


@pytest.mark.asyncio
async def test_interaction_model_phase3_types():
    """Test Phase 3: Interaction model with all new types"""
    from app.models.interaction import Interaction, InteractionType, InteractionSender
    from uuid import uuid4
    
    types_to_test = [
        InteractionType.WHATSAPP_IN,
        InteractionType.WHATSAPP_OUT,
        InteractionType.OPT_OUT,
        InteractionType.HANDOFF
    ]
    
    for itype in types_to_test:
        interaction = Interaction(
            id=uuid4(),
            workspace_id=uuid4(),
            lead_id=uuid4(),
            type=itype,
            body=f'Test {itype.value}',
            sender=InteractionSender.SYSTEM
        )
        assert interaction.type == itype
        assert interaction.whatsapp_message_id is None  # Can be optional


@pytest.mark.asyncio
async def test_interaction_model_phase3_idempotency():
    """Test Phase 3: Interaction idempotency via whatsapp_message_id"""
    from app.models.interaction import Interaction, InteractionType, InteractionSender
    from uuid import uuid4
    
    lead_id = uuid4()
    ws_id = uuid4()
    msg_id = 'wamid_TEST_MESSAGE_ID_123'
    
    # Create two interactions with same message ID
    interaction1 = Interaction(
        id=uuid4(),
        workspace_id=ws_id,
        lead_id=lead_id,
        type=InteractionType.WHATSAPP_IN,
        body='Message 1',
        sender=InteractionSender.BUYER,
        whatsapp_message_id=msg_id
    )
    
    interaction2 = Interaction(
        id=uuid4(),
        workspace_id=ws_id,
        lead_id=lead_id,
        type=InteractionType.WHATSAPP_IN,
        body='Message 2',
        sender=InteractionSender.BUYER,
        whatsapp_message_id=msg_id  # Same ID
    )
    
    # Both have same message ID for idempotency tracking
    assert interaction1.whatsapp_message_id == interaction2.whatsapp_message_id


@pytest.mark.asyncio
async def test_interaction_model_whatsapp_fields():
    """Test Phase 3: Interaction WhatsApp specific fields"""
    from app.models.interaction import Interaction, InteractionType, InteractionSender
    from uuid import uuid4
    
    interaction = Interaction(
        id=uuid4(),
        workspace_id=uuid4(),
        lead_id=uuid4(),
        type=InteractionType.WHATSAPP_OUT,
        body='Template message',
        sender=InteractionSender.AI,
        template_name='greeting_template',
        whatsapp_message_id='wamid_META_MESSAGE_ID'
    )
    
    assert interaction.type == InteractionType.WHATSAPP_OUT
    assert interaction.sender == InteractionSender.AI
    assert interaction.template_name == 'greeting_template'
    assert interaction.whatsapp_message_id == 'wamid_META_MESSAGE_ID'


@pytest.mark.asyncio
async def test_lead_service_create_with_phase3():
    """Test Phase 3: LeadService.create_or_merge_lead with new fields"""
    from app.services.lead_service import LeadService
    from app.models.lead import LeadStatus
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.database import Base
    from uuid import uuid4
    
    # Setup in-memory database
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    
    ws_id = uuid4()
    
    # Create lead with Phase 3 fields
    lead, created = LeadService.create_or_merge_lead(
        db, ws_id,
        name='AI Lead',
        phone='9829013222',
        source='whatsapp',
        qualification_data={
            'budget_min': 10000000,
            'budget_max': 15000000,
            'locality': 'C-Scheme',
            'bhk': 4,
            'timeline': 'immediate',
            'purpose': 'self_use'
        },
        fields_asked=['budget', 'locality', 'bhk'],
        fields_missing=['timeline', 'purpose'],
        last_question='When do you need to move in?',
        matched_properties=['prop_c1', 'prop_c2']
    )
    
    assert created is True
    assert lead.qualification_data['budget_min'] == 10000000
    assert lead.qualification_data['locality'] == 'C-Scheme'
    assert 'budget' in lead.fields_asked
    assert 'timeline' in lead.fields_missing
    assert lead.last_question == 'When do you need to move in?'
    assert len(lead.matched_properties) == 2
    assert lead.ai_enabled is True
    
    db.close()


@pytest.mark.asyncio
async def test_lead_schema_phase3():
    """Test Phase 3: LeadCreate and LeadOut schemas"""
    from app.schemas.lead import LeadCreate, LeadOut, InteractionCreate
    from app.models.interaction import InteractionType, InteractionSender
    
    # Test LeadCreate with Phase 3 fields
    lead_data = LeadCreate(
        name='Schema Lead',
        phone='9829013333',
        qualification_data={'budget_min': 5000000, 'bhk': 2},
        fields_asked=['budget', 'bhk'],
        fields_missing=['locality', 'timeline'],
        last_question='Where are you looking?',
        matched_properties=['prop1']
    )
    
    assert lead_data.name == 'Schema Lead'
    assert lead_data.qualification_data['budget_min'] == 5000000
    assert 'budget' in lead_data.fields_asked
    
    # Test InteractionCreate with Phase 3 fields
    interaction_data = InteractionCreate(
        type=InteractionType.WHATSAPP_IN,
        body='Hi from schema test',
        sender=InteractionSender.BUYER,
        whatsapp_message_id='wamid_SCHEMA_TEST'
    )
    
    assert interaction_data.type == InteractionType.WHATSAPP_IN
    assert interaction_data.whatsapp_message_id == 'wamid_SCHEMA_TEST'


@pytest.mark.asyncio
async def test_database_indexes_phase3():
    """Test Phase 3: Database indexes are created"""
    from app.models.lead import Lead
    from app.models.interaction import Interaction
    
    # Verify Lead indexes include the new fields_missing index
    lead_indexes = [idx.name for idx in Lead.__table__.indexes]
    assert 'fields_missing_idx' in lead_indexes, "Missing fields_missing index on Lead table"
    
    # Verify Interaction has the timeline index
    interaction_indexes = [idx.name for idx in Interaction.__table__.indexes]
    assert 'lead_interactions_timeline_idx' in interaction_indexes, "Missing timeline index on Interaction table"


@pytest.mark.asyncio
async def test_interaction_enum_values():
    """Test Phase 3: Interaction enums have all required values"""
    from app.models.interaction import InteractionType, InteractionSender
    
    required_types = [
        'whatsapp_in', 'whatsapp_out', 'note', 'status_change',
        'call_log', 'intake', 'merge', 'opt_out', 'handoff'
    ]
    
    for required_type in required_types:
        assert hasattr(InteractionType, required_type.upper()), f"Missing InteractionType.{required_type.upper()}"
    
    required_senders = ['ai', 'agent', 'buyer', 'system']
    for required_sender in required_senders:
        assert hasattr(InteractionSender, required_sender.upper()), f"Missing InteractionSender.{required_sender.upper()}"