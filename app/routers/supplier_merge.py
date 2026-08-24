from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.supplier_merge_suggestion import (
    SupplierMergeSuggestionDecision,
    SupplierMergeSuggestionResponse,
)
from app.service_impl.supplier_merge_service_impl import SupplierMergeServiceImpl
from app.services.supplier_merge_service import SupplierMergeService

# Kept under the sourcing prefix: these are consolidation alerts owned by this
# module, not part of the Supplier CRUD surface owned by the supplier module.
router = APIRouter(
    prefix="/api/v1/spend/sourcing/merge-suggestions",
    tags=["Supplier Consolidation"],
)


def get_supplier_merge_service(
    db: AsyncSession = Depends(get_db),
) -> SupplierMergeService:
    """
    Dependency that builds the service with a request-scoped DB session.
    """
    return SupplierMergeServiceImpl(db)


@router.get("", response_model=List[SupplierMergeSuggestionResponse])
async def list_suggestions(
    status: Optional[str] = Query(None, description="Filter by status, e.g. PENDING"),
    min_score: Optional[Decimal] = Query(
        None, ge=0, le=1, description="Minimum similarity score, 0-1"
    ),
    skip: int = Query(0, ge=0),
    take: int = Query(50, ge=1, le=200),
    service: SupplierMergeService = Depends(get_supplier_merge_service),
) -> List[SupplierMergeSuggestionResponse]:
    return await service.list_suggestions(
        status=status, min_score=min_score, skip=skip, take=take
    )


@router.get("/{suggestion_id}", response_model=SupplierMergeSuggestionResponse)
async def get_suggestion(
    suggestion_id: str,
    service: SupplierMergeService = Depends(get_supplier_merge_service),
) -> SupplierMergeSuggestionResponse:
    suggestion = await service.get_suggestion(suggestion_id)
    if not suggestion:
        raise HTTPException(status_code=404, detail="Merge suggestion not found")
    return suggestion


@router.patch("/{suggestion_id}/decision", response_model=SupplierMergeSuggestionResponse)
async def decide_suggestion(
    suggestion_id: str,
    payload: SupplierMergeSuggestionDecision,
    service: SupplierMergeService = Depends(get_supplier_merge_service),
) -> SupplierMergeSuggestionResponse:
    try:
        suggestion = await service.decide_suggestion(suggestion_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not suggestion:
        raise HTTPException(status_code=404, detail="Merge suggestion not found")
    return suggestion
