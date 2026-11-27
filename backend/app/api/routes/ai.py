from fastapi import APIRouter

router = APIRouter()


@router.get("/status")
async def ai_status():
    return {
        "status": "available",
        "service": "SHAKTI AI Intelligence"
    }
