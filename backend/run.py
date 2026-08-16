import uvicorn
from app.config.settings import settings

if __name__ == "__main__":
    print(f"Starting Unveil API on port {settings.port}...")
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=True)
