from fastapi import APIRouter

from app.config import settings

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "environment": settings.environment,
        "openai_configured": bool(settings.openai_api_key),
        "smtp_configured": bool(settings.smtp_host and settings.owner_email),
    }
