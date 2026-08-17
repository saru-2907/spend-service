from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/spend/classification", tags=["Classification"])

@router.get("/rules")
async def get_rules():
    return {"message": "Classification rules endpoint stub"}
