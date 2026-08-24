from fastapi import APIRouter

router = APIRouter(prefix="/spend/classification", tags=["Classification"])

@router.get("/rules")
async def get_rules():
    return {"message": "Classification rules endpoint stub"}
