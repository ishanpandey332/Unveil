from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request
from app.config.pricing import get_tier_limits
from app.models.domain import Profile
import contextvars

# Context variable to hold the current user for dynamic rate limiting
current_user_ctx = contextvars.ContextVar("current_user_ctx", default=None)

def get_user_id_or_ip(request: Request) -> str:
    user: Profile = getattr(request.state, "user", None)
    if user:
        return user.id
    return get_remote_address(request)

limiter = Limiter(key_func=get_user_id_or_ip)

def detect_limit_func() -> str:
    user = current_user_ctx.get()
    tier = "free"
    if user and user.subscription_status == "active":
        tier = user.subscription_tier or "free"
    
    limits = get_tier_limits(tier)
    scans_per_hour = limits.get("scansPerHour", 20)
    if scans_per_hour == -1:
        return "10000/hour"
    return f"{scans_per_hour}/hour"

def video_limit_func() -> str:
    user = current_user_ctx.get()
    tier = "free"
    if user and user.subscription_status == "active":
        tier = user.subscription_tier or "free"
    
    limits = get_tier_limits(tier)
    video_scans_per_hour = limits.get("videoScansPerHour", 5)
    if video_scans_per_hour == -1:
        return "1000/hour"
    return f"{video_scans_per_hour}/hour"
