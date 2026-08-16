import hashlib
import hmac
import random
import string
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime, timedelta

from app.database.connection import get_db
from app.models.domain import Profile
from app.middleware.auth import get_current_user_and_set_state
from app.config.settings import settings
from app.config.pricing import TIERS
from pydantic import BaseModel

router = APIRouter()

class CheckoutRequest(BaseModel):
    priceId: str

class VerifyPaymentRequest(BaseModel):
    razorpay_payment_id: str = None
    razorpay_subscription_id: str = None
    razorpay_signature: str = None

@router.post("/checkout")
async def create_checkout(
    request: Request,
    body: CheckoutRequest,
    current_user: Profile = Depends(get_current_user_and_set_state)
):
    price_id = body.priceId
    if not price_id:
        raise HTTPException(status_code=400, detail="Plan/Price ID is required")
        
    if current_user.subscription_status == 'active':
        raise HTTPException(status_code=400, detail="You already have an active subscription")
        
    # Since we are mocking Razorpay if not provided in settings, we do what Express did
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        print('Razorpay keys not configured. Falling back to Sandbox Mode.')
        mock_sub_id = 'sub_mock_' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=13))
        return {
            "keyId": 'rzp_test_mock_sandbox',
            "subscriptionId": mock_sub_id,
            "isMock": True
        }
        
    # Real Razorpay Mode
    plan_id = TIERS["pro"].get("razorpayPlanIdYearly") if price_id == TIERS["pro"].get("stripePriceIdYearly") else TIERS["pro"].get("razorpayPlanIdMonthly")
    
    # Using requests or httpx to call razorpay api (since razorpay python sdk might not be fully async)
    import razorpay
    client = razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))
    
    try:
        # Note: razorpay client is sync
        subscription = client.subscription.create({
            "plan_id": plan_id,
            "customer_notify": 1,
            "total_count": 12,
            "notes": {
                "userId": current_user.id
            }
        })
        
        return {
            "keyId": settings.razorpay_key_id,
            "subscriptionId": subscription['id'],
            "isMock": False
        }
    except Exception as e:
        print(f"Razorpay checkout error: {e}")
        raise HTTPException(status_code=500, detail="Failed to initiate payment session")

@router.post("/verify")
async def verify_payment(
    request: Request,
    body: VerifyPaymentRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    sub_id = body.razorpay_subscription_id
    if not sub_id:
        raise HTTPException(status_code=400, detail="Subscription ID is required")
        
    if sub_id.startswith('sub_mock_'):
        current_user.subscription_status = 'active'
        current_user.subscription_tier = 'pro'
        current_user.stripe_subscription_id = sub_id
        current_user.subscription_ends_at = datetime.utcnow() + timedelta(days=30)
        await db.commit()
        return {"success": True, "message": "Mock payment verified successfully!"}
        
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise HTTPException(status_code=503, detail="Payment keys missing on server.")
        
    if not body.razorpay_payment_id or not body.razorpay_signature:
        raise HTTPException(status_code=400, detail="Signature parameters missing")
        
    payload = body.razorpay_payment_id + "|" + sub_id
    expected_signature = hmac.new(
        settings.razorpay_key_secret.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    if expected_signature != body.razorpay_signature:
        raise HTTPException(status_code=400, detail="Payment signature verification failed")
        
    current_user.subscription_status = 'active'
    current_user.subscription_tier = 'pro'
    current_user.stripe_subscription_id = sub_id
    current_user.subscription_ends_at = datetime.utcnow() + timedelta(days=30)
    await db.commit()
    
    return {"success": True, "message": "Payment verified and subscription activated!"}

@router.post("/cancel")
async def cancel_subscription(
    request: Request,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    sub_id = current_user.stripe_subscription_id
    if not sub_id:
        raise HTTPException(status_code=400, detail="No active subscription found")
        
    if settings.razorpay_key_id and settings.razorpay_key_secret and not sub_id.startswith('sub_mock_'):
        import razorpay
        client = razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))
        try:
            client.subscription.cancel(sub_id)
        except Exception as e:
            print(f"Razorpay API cancel warning: {e}")
            
    current_user.subscription_status = 'cancelled'
    current_user.subscription_tier = 'free'
    current_user.subscription_ends_at = None
    await db.commit()
    
    return {"success": True, "message": "Subscription successfully cancelled."}

@router.get("/subscription")
async def get_subscription(
    request: Request,
    current_user: Profile = Depends(get_current_user_and_set_state)
):
    tier = current_user.subscription_tier or 'free'
    status = current_user.subscription_status or 'free'
    return {
        "status": status,
        "tier": tier,
        "endsAt": current_user.subscription_ends_at,
        "limits": TIERS.get(tier, TIERS['free'])['limits']
    }
