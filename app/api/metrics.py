from fastapi import APIRouter

from app.services.storage_service import get_metrics

router = APIRouter(tags=["metrics"])


@router.get("/api/metrics")
async def metrics() -> dict:
    return await get_metrics()
