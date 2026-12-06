from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.middleware.rate_limit import limiter
from app.api.v1 import auth, detect, stripe, payments
import uvicorn
from app.config.settings import settings

app = FastAPI(
    title="Unveil API",
    description="FastAPI backend for Unveil AI Detector",
    version="1.0.0"
)

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail},
    )

# Setup slowapi rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware setup (mimicking Express `cors()`)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For production, restrict this to FRONTEND_URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Trust proxy for rate limiting (if behind reverse proxy)
# Handled automatically by uvicorn/fastapi typically, but slowapi uses remote_addr

# Mount routers
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(detect.router, prefix="/api/detect", tags=["detect"])
app.include_router(detect.router, prefix="/api/v1/detect", tags=["detect-v1"])
app.include_router(stripe.router, prefix="/api/stripe", tags=["stripe"])
app.include_router(payments.router, prefix="/api/payments", tags=["payments"])

@app.get("/")
async def root():
    return {"message": "Unveil API is running 🚀"}

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=True)
