import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_invite_creation_and_acceptance(client: AsyncClient):
    # 1. Sign up Owner
    owner_res = await client.post("/api/v1/auth/signup", json={
        "name": "Owner Sharma",
        "email": "owner@jaipurhomes.in",
        "password": "Password123!",
        "workspace_name": "Jaipur Homes Realty"
    })
    assert owner_res.status_code == 201
    owner_token = owner_res.cookies.get("access_token")

    # 2. Owner creates invite for Agent
    invite_res = await client.post("/api/v1/invites", json={
        "email": "new_agent@jaipurhomes.in",
        "role": "Agent"
    }, cookies={"access_token": owner_token})
    assert invite_res.status_code == 201
    invite_data = invite_res.json()
    token = invite_data["token"]
    assert invite_data["email"] == "new_agent@jaipurhomes.in"
    assert invite_data["role"] == "Agent"

    # 3. Public preview of invite
    preview_res = await client.get(f"/api/v1/invites/{token}")
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert preview["email"] == "new_agent@jaipurhomes.in"
    assert preview["workspace_name"] == "Jaipur Homes Realty"

    # 4. Agent accepts invite
    accept_res = await client.post("/api/v1/invites/accept", json={
        "token": token,
        "name": "Arjun Agent",
        "password": "AgentSecurePassword123!"
    })
    assert accept_res.status_code == 200
    accept_data = accept_res.json()
    assert accept_data["user"]["name"] == "Arjun Agent"
    assert accept_data["user"]["role"] == "Agent"
    assert accept_data["workspace"]["name"] == "Jaipur Homes Realty"
    assert "access_token" in accept_res.cookies

    # 5. Cannot re-accept the same invite
    reaccept_res = await client.post("/api/v1/invites/accept", json={
        "token": token,
        "name": "Arjun Agent",
        "password": "AgentSecurePassword123!"
    })
    assert reaccept_res.status_code == 400
