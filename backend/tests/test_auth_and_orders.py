import pytest
import time
from httpx import AsyncClient, ASGITransport
from backend.app.main import app

@pytest.mark.asyncio
async def test_auth_signup_signin_and_profile():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Signup valid user
        unique_suffix = f"abc123xyz_{int(time.time() * 1000)}"
        signup_res = await ac.post("/api/auth/signup", json={
            "username": f"user_{unique_suffix}",
            "email": f"User.{unique_suffix}@Example.com",
            "password": "securepassword123",
            "name": "Test User",
            "address": "123 Main St, Bengaluru",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 1000
        })
        assert signup_res.status_code == 200, signup_res.text
        data = signup_res.json()
        assert "token" in data or "access_token" in data
        token = data.get("token") or data.get("access_token")
        assert data["user"]["email"] == f"user.{unique_suffix}@example.com" # normalized

        # 2. Duplicate signup -> 409 Conflict
        dup_res = await ac.post("/api/auth/signup", json={
            "username": f"user_{unique_suffix}",
            "email": f"other.{unique_suffix}@example.com",
            "password": "securepassword123"
        })
        assert dup_res.status_code == 409

        # 3. Signin valid user
        login_res = await ac.post("/api/auth/login", json={
            "username": f"user_{unique_suffix}",
            "password": "securepassword123"
        })
        assert login_res.status_code == 200
        login_data = login_res.json()
        assert "token" in login_data or "access_token" in login_data

        # 4. Signin wrong password -> 401
        wrong_res = await ac.post("/api/auth/login", json={
            "username": f"user_{unique_suffix}",
            "password": "wrongpassword"
        })
        assert wrong_res.status_code == 401

        # 5. Get profile / me with Bearer auth
        me_res = await ac.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_res.status_code == 200
        me_data = me_res.json()
        assert me_data["username"] == f"user_{unique_suffix}"
        assert "password_hash" not in me_data
        assert "hashed_password" not in me_data

        # 6. Update profile
        patch_res = await ac.patch("/api/auth/profile", headers={"Authorization": f"Bearer {token}"}, json={
            "budget": 2000,
            "diet": "jain"
        })
        assert patch_res.status_code == 200
        assert patch_res.json()["budget"] == 2000
        assert patch_res.json()["diet"] == "jain"

