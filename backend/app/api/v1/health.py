"""Health and database readiness endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from app.core.config import Settings, get_settings
from app.database.mongo import mongo_manager

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health_check(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@router.get("/db")
async def db_readiness() -> dict:
    ok = await mongo_manager.ping()
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB is not reachable.",
        )
    return {"status": "ready", "database": "mongodb"}
