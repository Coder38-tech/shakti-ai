from fastapi import APIRouter

router = APIRouter()


@router.get("/status")
async def replay_status():
    return {
        "status": "available",
        "service": "SHAKTI AI Replay"
    }
