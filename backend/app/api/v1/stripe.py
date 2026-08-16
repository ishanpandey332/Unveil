import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime
import time

from app.database.connection import get_db
from app.models.domain import Profile
from app.middleware.auth import get_current_user_and_set_state
from app.config.settings import settings
from app.config.pricing import TIERS, get_tier_by_price_id
from pydantic import BaseModel

router = APIRouter()

if settings.stripe_secret_key:
    stripe.api_key = settings.stripe_secret_key
    # Optional: set api_version='2025-02-24.acacia' if required
    # stripe.api_version = "2025-02-24.acacia"

class CheckoutRequest(BaseModel):
    priceId: str

def require_stripe():
    if not settings.stripe_secret_key:
        raise HTTPException(status_code=503, detail="Payments not configured. Add STRIPE_SECRET_KEY to enable.")
    return True

@router.post("/checkout")
async def create_checkout(
    request: Request,
    body: CheckoutRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    require_stripe()
    price_id = body.priceId
    if not price_id:
        raise HTTPException(status_code=400, detail="Price ID is required")
        
    if current_user.subscription_status == 'active':
        raise HTTPException(status_code=400, detail="You already have an active subscription")
        
    customer_id = current_user.stripe_customer_id
    if not customer_id:
        customer = stripe.Customer.create(
            email=current_user.email,
            metadata={"userId": current_user.id}
        )
        customer_id = customer.id
        current_user.stripe_customer_id = customer_id
        await db.commit()
        
    session = stripe.checkout.Session.create(
        customer=customer_id,
        payment_method_types=['card'],
        mode='subscription',
        line_items=[{
            'price': price_id,
            'quantity': 1
        }],
        success_url=f"{settings.frontend_url}/dashboard?checkout=success",
        cancel_url=f"{settings.frontend_url}/pricing?checkout=cancelled",
        metadata={"userId": current_user.id},
        subscription_data={"metadata": {"userId": current_user.id}}
    )
    return {"url": session.url, "sessionId": session.id}

@router.post("/portal")
async def create_portal(
    request: Request,
    current_user: Profile = Depends(get_current_user_and_set_state)
):
    require_stripe()
    if not current_user.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No subscription found")
        
    session = stripe.billing_portal.Session.create(
        customer=current_user.stripe_customer_id,
        return_url=f"{settings.frontend_url}/dashboard"
    )
    return {"url": session.url}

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

@router.post("/webhook")
async def handle_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    require_stripe()
    
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    webhook_secret = settings.stripe_webhook_secret
    
    if not sig_header or not webhook_secret:
        raise HTTPException(status_code=400, detail="Invalid signature or secret")
        
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except Exception as e:
        print(f"Webhook signature verification failed: {e}")
        raise HTTPException(status_code=400, detail="Invalid signature")
        
    print(f"Stripe webhook: {event['type']}")
    
    try:
        if event['type'] == 'checkout.session.completed':
            session = event['data']['object']
            user_id = session.get('metadata', {}).get('userId')
            subscription_id = session.get('subscription')
            if user_id and subscription_id:
                subscription = stripe.Subscription.retrieve(subscription_id)
                price_id = subscription['items']['data'][0]['price']['id']
                tier = get_tier_by_price_id(price_id)
                
                result = await db.execute(select(Profile).where(Profile.id == user_id))
                user = result.scalars().first()
                if user:
                    user.subscription_status = 'active'
                    user.subscription_tier = tier
                    user.stripe_subscription_id = subscription_id
                    user.subscription_ends_at = datetime.fromtimestamp(subscription['current_period_end'])
                    await db.commit()
                    print(f"User {user_id} subscribed to {tier}")
                    
        elif event['type'] == 'customer.subscription.updated':
            subscription = event['data']['object']
            user_id = subscription.get('metadata', {}).get('userId')
            if user_id:
                price_id = subscription['items']['data'][0]['price']['id']
                tier = get_tier_by_price_id(price_id)
                
                result = await db.execute(select(Profile).where(Profile.id == user_id))
                user = result.scalars().first()
                if user:
                    user.subscription_status = subscription['status']
                    user.subscription_tier = tier if subscription['status'] == 'active' else 'free'
                    user.subscription_ends_at = datetime.fromtimestamp(subscription['current_period_end'])
                    await db.commit()
                    print(f"User {user_id} subscription updated: {subscription['status']}")
                    
        elif event['type'] == 'customer.subscription.deleted':
            subscription = event['data']['object']
            user_id = subscription.get('metadata', {}).get('userId')
            if user_id:
                result = await db.execute(select(Profile).where(Profile.id == user_id))
                user = result.scalars().first()
                if user:
                    user.subscription_status = 'cancelled'
                    user.subscription_tier = 'free'
                    user.subscription_ends_at = None
                    await db.commit()
                    print(f"User {user_id} subscription cancelled")
                    
        elif event['type'] == 'invoice.payment_failed':
            invoice = event['data']['object']
            customer_id = invoice.get('customer')
            if customer_id:
                result = await db.execute(select(Profile).where(Profile.stripe_customer_id == customer_id))
                user = result.scalars().first()
                if user:
                    print(f"Payment failed for user {user.id}")
                    
        return {"received": True}
    except Exception as e:
        print(f"Webhook processing error: {e}")
        raise HTTPException(status_code=500, detail="Webhook processing failed")
