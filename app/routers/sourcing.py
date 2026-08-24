from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.sourcing_opportunity import (
    SourcingOpportunityResponse,
    SourcingOpportunityUpdate,
)
from app.service_impl.sourcing_service_impl import SourcingServiceImpl
from app.services.sourcing_service import SourcingService

router = APIRouter(prefix="/api/v1/spend/sourcing", tags=["Sourcing Opportunities"])


def get_sourcing_service(db: AsyncSession = Depends(get_db)) -> SourcingService:
    """
    Dependency that builds the service with a request-scoped DB session.
    """
    return SourcingServiceImpl(db)


@router.get("/opportunities", response_model=List[SourcingOpportunityResponse])
async def list_opportunities(
    status: Optional[str] = Query(None, description="Filter by status, e.g. OPEN"),
    skip: int = Query(0, ge=0),
    take: int = Query(50, ge=1, le=200),
    service: SourcingService = Depends(get_sourcing_service),
) -> List[SourcingOpportunityResponse]:
    return await service.list_opportunities(status=status, skip=skip, take=take)


@router.get("/opportunities/{opportunity_id}", response_model=SourcingOpportunityResponse)
async def get_opportunity(
    opportunity_id: str,
    service: SourcingService = Depends(get_sourcing_service),
) -> SourcingOpportunityResponse:
    opportunity = await service.get_opportunity(opportunity_id)
    if not opportunity:
        raise HTTPException(status_code=404, detail="Sourcing opportunity not found")
    return opportunity


@router.patch("/opportunities/{opportunity_id}", response_model=SourcingOpportunityResponse)
async def update_opportunity(
    opportunity_id: str,
    payload: SourcingOpportunityUpdate,
    service: SourcingService = Depends(get_sourcing_service),
) -> SourcingOpportunityResponse:
    opportunity = await service.update_opportunity(opportunity_id, payload)
    if not opportunity:
        raise HTTPException(status_code=404, detail="Sourcing opportunity not found")
    return opportunity
