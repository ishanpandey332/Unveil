import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    port: int = Field(8000, validation_alias="PORT")
    database_url: str = Field(..., validation_alias="DATABASE_URL")
    
    # Groq AI
    groq_api_key: str | None = Field(None, validation_alias="GROQ_API_KEY")

    # Google AI Studio (Optional free-tier vision/video fallback)
    gemini_api_key: str | None = Field(None, validation_alias="GEMINI_API_KEY")
    
    # Sightengine (Optional - image/video only, 500/day free quota)
    sightengine_user: str | None = Field(None, validation_alias="SIGHTENGINE_USER")
    sightengine_secret: str | None = Field(None, validation_alias="SIGHTENGINE_SECRET")
    sightengine_daily_limit: int = Field(500, validation_alias="SIGHTENGINE_DAILY_LIMIT")
    
    # Google Fact Check (Optional - fake news only)
    google_fact_check_key: str | None = Field(None, validation_alias="GOOGLE_FACT_CHECK_KEY")
    
    # JWT Auth
    jwt_secret: str = Field(..., validation_alias="JWT_SECRET")
    
    # Stripe (Optional)
    stripe_secret_key: str | None = Field(None, validation_alias="STRIPE_SECRET_KEY")
    stripe_webhook_secret: str | None = Field(None, validation_alias="STRIPE_WEBHOOK_SECRET")
    stripe_pro_monthly_price_id: str | None = Field(None, validation_alias="STRIPE_PRO_MONTHLY_PRICE_ID")
    stripe_pro_yearly_price_id: str | None = Field(None, validation_alias="STRIPE_PRO_YEARLY_PRICE_ID")
    
    # Razorpay (Optional)
    razorpay_key_id: str | None = Field(None, validation_alias="RAZORPAY_KEY_ID")
    razorpay_key_secret: str | None = Field(None, validation_alias="RAZORPAY_KEY_SECRET")
    razorpay_pro_monthly_plan_id: str | None = Field(None, validation_alias="RAZORPAY_PRO_MONTHLY_PLAN_ID")
    razorpay_pro_yearly_plan_id: str | None = Field(None, validation_alias="RAZORPAY_PRO_YEARLY_PLAN_ID")
    
    # Frontend
    frontend_url: str = Field("http://localhost:5173", validation_alias="FRONTEND_URL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
