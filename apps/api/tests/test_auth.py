import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signup_flow(client: AsyncClient):
    payload = {
        "name": "Rohit Sharma",
        "email": "rohit@apexrealty.in",
        "password": "SecurePassword123!",
        "workspace_name": "Apex Realty Jaipur"
    }
    response = await client.post("/api/v1/auth/signup", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["name"] == "Rohit Sharma"
    assert data["user"]["email"] == "rohit@apexrealty.in"
    assert data["user"]["role"] == "Owner"
    assert data["workspace"]["name"] == "Apex Realty Jaipur"

    # Verify httpOnly cookies are set
    cookies = response.cookies
    assert "access_token" in cookies
    assert "refresh_token" in cookies


@pytest.mark.asyncio
async def test_duplicate_signup_rejected(client: AsyncClient):
    payload = {
        "name": "Rohit Sharma",
        "email": "rohit@apexrealty.in",
        "password": "SecurePassword123!",
        "workspace_name": "Apex Realty Jaipur"
    }
    res1 = await client.post("/api/v1/auth/signup", json=payload)
    assert res1.status_code == 201

    res2 = await client.post("/api/v1/auth/signup", json=payload)
    assert res2.status_code == 400
    assert "already exists" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_login_success_and_failure(client: AsyncClient):
    # Setup user
    await client.post("/api/v1/auth/signup", json={
        "name": "Rohit Sharma",
        "email": "rohit@apexrealty.in",
        "password": "SecurePassword123!",
        "workspace_name": "Apex Realty Jaipur"
    })

    # Wrong password
    bad_login = await client.post("/api/v1/auth/login", json={
        "email": "rohit@apexrealty.in",
        "password": "WrongPassword!"
    })
    assert bad_login.status_code == 401

    # Correct login
    good_login = await client.post("/api/v1/auth/login", json={
        "email": "rohit@apexrealty.in",
        "password": "SecurePassword123!"
    })
    assert good_login.status_code == 200
    assert "access_token" in good_login.cookies
    assert "refresh_token" in good_login.cookies


@pytest.mark.asyncio
async def test_get_me_endpoint(client: AsyncClient):
    signup_res = await client.post("/api/v1/auth/signup", json={
        "name": "Rohit Sharma",
        "email": "rohit@apexrealty.in",
        "password": "SecurePassword123!",
        "workspace_name": "Apex Realty Jaipur"
    })
    access_cookie = signup_res.cookies.get("access_token")

    # Call /auth/me with cookie
    me_res = await client.get("/api/v1/auth/me", cookies={"access_token": access_cookie})
    assert me_res.status_code == 200
    data = me_res.json()
    assert data["user"]["email"] == "rohit@apexrealty.in"
    assert data["workspace"]["name"] == "Apex Realty Jaipur"


@pytest.mark.asyncio
async def test_logout_clears_cookies(client: AsyncClient):
    logout_res = await client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    # Cookie deletion sends expired max-age or empty value
    assert logout_res.headers.get("set-cookie") is not None
