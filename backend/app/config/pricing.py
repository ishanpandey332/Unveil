from app.config.settings import settings

TIERS = {
    "free": {
        "name": "Free",
        "price": 0,
        "limits": {
            "scansPerHour": 20,
            "videoScansPerHour": 5,
            "historyDays": 7
        },
        "features": [
            "20 scans per hour",
            "5 video scans per hour",
            "7-day history",
            "All detection types",
            "Browser extension"
        ]
    },
    "pro": {
        "name": "Pro",
        "priceMonthly": 15,
        "priceYearly": 144,
        "stripePriceIdMonthly": settings.stripe_pro_monthly_price_id or "price_pro_monthly",
        "stripePriceIdYearly": settings.stripe_pro_yearly_price_id or "price_pro_yearly",
        "razorpayPlanIdMonthly": settings.razorpay_pro_monthly_plan_id or "plan_pro_monthly",
        "razorpayPlanIdYearly": settings.razorpay_pro_yearly_plan_id or "plan_pro_yearly",
        "limits": {
            "scansPerHour": 200,
            "videoScansPerHour": 50,
            "historyDays": 90
        },
        "features": [
            "200 scans per hour",
            "50 video scans per hour",
            "90-day history",
            "PDF report export",
            "Priority support",
            "API access"
        ]
    },
    "enterprise": {
        "name": "Enterprise",
        "price": "custom",
        "limits": {
            "scansPerHour": -1,
            "videoScansPerHour": -1,
            "historyDays": 365
        },
        "features": [
            "Unlimited scans",
            "1-year history",
            "Custom API limits",
            "Dedicated support",
            "SLA guarantee",
            "Team management"
        ]
    }
}

def get_tier_limits(tier: str = "free") -> dict:
    return TIERS.get(tier, TIERS["free"]).get("limits", {})

def get_tier_by_price_id(price_id: str) -> str:
    pro_ids = [
        TIERS["pro"].get("stripePriceIdMonthly"),
        TIERS["pro"].get("stripePriceIdYearly"),
        TIERS["pro"].get("razorpayPlanIdMonthly"),
        TIERS["pro"].get("razorpayPlanIdYearly")
    ]
    if price_id in pro_ids:
        return "pro"
    return "free"
