from fastapi import APIRouter

router = APIRouter(prefix="/spend/analytics", tags=["Analytics & Budgets"])

@router.get("/summary")
async def get_spend_summary():
    return {"message": "Spend summary endpoint stub"}
