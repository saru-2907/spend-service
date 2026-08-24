from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.spend_signal import SpendSignalResponse
from app.service_impl.spend_signal_service_impl import SpendSignalServiceImpl
from app.services.spend_signal_service import SpendSignalService

router = APIRouter(prefix="/api/v1/spend/signals", tags=["Spend Signals"])


def get_spend_signal_service(db: AsyncSession = Depends(get_db)) -> SpendSignalService:
    """
    Dependency that builds the service with a request-scoped DB session.
    """
    return SpendSignalServiceImpl(db)


@router.get("", response_model=List[SpendSignalResponse])
async def list_signals(
    status: Optional[str] = Query(None, description="Filter by status, e.g. PENDING"),
    severity: Optional[str] = Query(None, description="Filter by severity, e.g. HIGH"),
    signal_type: Optional[str] = Query(None, description="Filter by signal type"),
    skip: int = Query(0, ge=0),
    take: int = Query(50, ge=1, le=200),
    service: SpendSignalService = Depends(get_spend_signal_service),
) -> List[SpendSignalResponse]:
    return await service.list_signals(
        status=status,
        severity=severity,
        signal_type=signal_type,
        skip=skip,
        take=take,
    )


@router.get("/{signal_id}", response_model=SpendSignalResponse)
async def get_signal(
    signal_id: str,
    service: SpendSignalService = Depends(get_spend_signal_service),
) -> SpendSignalResponse:
    signal = await service.get_signal(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Spend signal not found")
    return signal


@router.patch("/{signal_id}/resolve", response_model=SpendSignalResponse)
async def resolve_signal(
    signal_id: str,
    resolved_by: str = Query(..., description="User id closing the signal"),
    resolution_reason: Optional[str] = Query(None),
    resolution_notes: Optional[str] = Query(None),
    service: SpendSignalService = Depends(get_spend_signal_service),
) -> SpendSignalResponse:
    signal = await service.resolve_signal(
        signal_id,
        resolved_by=resolved_by,
        resolution_reason=resolution_reason,
        resolution_notes=resolution_notes,
    )
    if not signal:
        raise HTTPException(status_code=404, detail="Spend signal not found")
    return signal
