from fastapi import APIRouter

from app.config import settings

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "environment": settings.environment,
        "openai_configured": bool(settings.openai_api_key),
        "email_configured": bool(settings.resend_api_key and settings.owner_email),
    }
