from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: str
    email: EmailStr
    name: Optional[str] = None
    api_key: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    subscription_status: Optional[str] = None
    subscription_tier: Optional[str] = None
    subscription_ends_at: Optional[datetime] = None

    model_config = {
        "from_attributes": True
    }

class ApiKeyResponse(BaseModel):
    apiKey: Optional[str] = None

class AuthResponse(BaseModel):
    token: str
    user: UserOut
