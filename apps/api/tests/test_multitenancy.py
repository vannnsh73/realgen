import pytest
from httpx import AsyncClient
from app.models.lead import Lead, LeadScore, LeadStatus
from app.models.user import User, UserRole
from app.models.workspace import Workspace


@pytest.mark.asyncio
async def test_cross_workspace_lead_isolation(client: AsyncClient):
    """
    CRITICAL MULTI-TENANCY TEST (Working Rule #3):
    Proves that User in Workspace A cannot read or access Workspace B's leads.
    """
    # 1. Sign up Broker A (Workspace A)
    res_a = await client.post("/api/v1/auth/signup", json={
        "name": "Broker A",
        "email": "owner_a@agency-a.in",
        "password": "Password123!",
        "workspace_name": "Agency A Jaipur"
    })
    assert res_a.status_code == 201
    workspace_a_id = res_a.json()["workspace"]["id"]
    token_a = res_a.cookies.get("access_token")

    # 2. Sign up Broker B (Workspace B)
    res_b = await client.post("/api/v1/auth/signup", json={
        "name": "Broker B",
        "email": "owner_b@agency-b.in",
        "password": "Password123!",
        "workspace_name": "Agency B Jaipur"
    })
    assert res_b.status_code == 201
    workspace_b_id = res_b.json()["workspace"]["id"]
    token_b = res_b.cookies.get("access_token")

    # 3. Create Lead in Workspace A
    lead_a = Lead(
        workspace_id=workspace_a_id,
        name="Confidential Buyer A",
        phone="+919876543210",
        email="buyer_a@gmail.com",
        source="99acres",
        status=LeadStatus.NEW,
        score=LeadScore.HOT
    )
    await lead_a.insert()

    # 4. Create Lead in Workspace B
    lead_b = Lead(
        workspace_id=workspace_b_id,
        name="Secret Investor B",
        phone="+919876543211",
        email="buyer_b@gmail.com",
        source="MagicBricks",
        status=LeadStatus.NEW,
        score=LeadScore.HOT
    )
    await lead_b.insert()

    # 5. Broker A queries leads
    leads_resp_a = await client.get("/api/v1/test/leads", cookies={"access_token": token_a})
    assert leads_resp_a.status_code == 200
    data_a = leads_resp_a.json()
    assert data_a["workspace_id"] == workspace_a_id
    assert data_a["count"] == 1
    returned_names_a = [lead["name"] for lead in data_a["leads"]]
    assert "Confidential Buyer A" in returned_names_a
    assert "Secret Investor B" not in returned_names_a  # ABSOLUTELY NO LEAKAGE!

    # 6. Broker B queries leads
    leads_resp_b = await client.get("/api/v1/test/leads", cookies={"access_token": token_b})
    assert leads_resp_b.status_code == 200
    data_b = leads_resp_b.json()
    assert data_b["workspace_id"] == workspace_b_id
    assert data_b["count"] == 1
    returned_names_b = [lead["name"] for lead in data_b["leads"]]
    assert "Secret Investor B" in returned_names_b
    assert "Confidential Buyer A" not in returned_names_b  # ABSOLUTELY NO LEAKAGE!


@pytest.mark.asyncio
async def test_agent_role_scoping_fr3(client: AsyncClient):
    """
    FR-3: Agents see only assigned leads; owners and admins see all.
    """
    # 1. Sign up Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Sharma",
        "email": "owner@apexrealty.in",
        "password": "Password123!",
        "workspace_name": "Apex Realty"
    })
    workspace_id = owner_res.json()["workspace"]["id"]
    owner_token = owner_res.cookies.get("access_token")

    # 2. Invite Agent
    invite_res = await client.post("/api/v1/invites", json={
        "email": "agent@apexrealty.in",
        "role": "Agent"
    }, cookies={"access_token": owner_token})
    assert invite_res.status_code == 201
    invite_token = invite_res.json()["token"]

    # 3. Agent accepts invite
    agent_accept_res = await client.post("/api/v1/invites/accept", json={
        "token": invite_token,
        "name": "Vikram Agent",
        "password": "AgentPassword123!"
    })
    assert agent_accept_res.status_code == 200
    agent_id = agent_accept_res.json()["user"]["id"]
    agent_token = agent_accept_res.cookies.get("access_token")

    # 4. Create 2 leads in this workspace: Lead 1 unassigned, Lead 2 assigned to Agent
    lead_unassigned = Lead(
        workspace_id=workspace_id,
        name="Unassigned Inbound Lead",
        phone="+919876543220",
        status=LeadStatus.NEW,
        assigned_to=None
    )
    await lead_unassigned.insert()

    lead_assigned = Lead(
        workspace_id=workspace_id,
        name="Vikram Assigned Lead",
        phone="+919876543221",
        status=LeadStatus.NEW,
        assigned_to=agent_id
    )
    await lead_assigned.insert()

    # 5. Agent queries leads: MUST only see the assigned lead
    agent_leads = await client.get("/api/v1/test/leads", cookies={"access_token": agent_token})
    assert agent_leads.status_code == 200
    agent_data = agent_leads.json()
    assert agent_data["count"] == 1
    assert agent_data["leads"][0]["name"] == "Vikram Assigned Lead"

    # 6. Owner queries leads: MUST see BOTH leads
    owner_leads = await client.get("/api/v1/test/leads", cookies={"access_token": owner_token})
    assert owner_leads.status_code == 200
    owner_data = owner_leads.json()
    assert owner_data["count"] == 2
