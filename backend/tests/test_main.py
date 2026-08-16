import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient):
    response = await async_client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Unveil API is running 🚀"}

@pytest.mark.asyncio
async def test_signup_validation(async_client: AsyncClient):
    # Test that validation errors are returned correctly (422) for missing fields
    response = await async_client.post(
        "/api/auth/signup",
        json={"email": "bademail"} # Missing name and password, invalid email format
    )
    assert response.status_code == 422
