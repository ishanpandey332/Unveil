import secrets
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database.connection import get_db
from app.models.domain import Profile
from app.schemas.user import UserCreate, UserLogin, UserOut, AuthResponse, ApiKeyResponse
from app.auth.security import get_password_hash, verify_password, create_access_token
from app.middleware.auth import get_current_user_and_set_state
from app.middleware.rate_limit import limiter

router = APIRouter()

@router.post("/signup", response_model=AuthResponse)
@limiter.limit("10/15minute")
async def signup(request: Request, user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Profile).where(Profile.email == user_in.email))
    existing_user = result.scalars().first()
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")
    
    hashed_password = get_password_hash(user_in.password)
    
    new_user = Profile(
        name=user_in.name,
        email=user_in.email,
        password=hashed_password
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    token = create_access_token({"id": new_user.id, "email": new_user.email})
    return {"token": token, "user": new_user}

@router.post("/login", response_model=AuthResponse)
@limiter.limit("10/15minute")
async def login(request: Request, user_in: UserLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Profile).where(Profile.email == user_in.email))
    user = result.scalars().first()
    
    if not user or not user.password:
        raise HTTPException(status_code=400, detail="Invalid credentials")
        
    if not verify_password(user_in.password, user.password):
        raise HTTPException(status_code=400, detail="Invalid credentials")
        
    token = create_access_token({"id": user.id, "email": user.email})
    return {"token": token, "user": user}

@router.get("/me", response_model=UserOut)
async def get_me(request: Request, current_user: Profile = Depends(get_current_user_and_set_state)):
    return current_user

@router.get("/api-key", response_model=ApiKeyResponse)
async def get_api_key(request: Request, current_user: Profile = Depends(get_current_user_and_set_state)):
    return {"apiKey": current_user.api_key}

@router.post("/api-key", response_model=ApiKeyResponse)
async def generate_api_key(request: Request, current_user: Profile = Depends(get_current_user_and_set_state), db: AsyncSession = Depends(get_db)):
    # Generate API key mimicking Express crypto.randomBytes(24).toString('hex')
    new_api_key = "uv_live_" + secrets.token_hex(24)
    current_user.api_key = new_api_key
    await db.commit()
    await db.refresh(current_user)
    return {"apiKey": new_api_key}
