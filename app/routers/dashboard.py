from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.dashboard import (
    AddressabilityResponse,
    DashboardOverviewResponse,
    NeedsAttentionResponse,
    SpendByCategoryResponse,
    SpendTrendResponse,
    SupplierConcentrationResponse,
    TailSpendDriversResponse,
    TimeRangesResponse,
)
from app.service_impl.dashboard_service_impl import (
    DashboardServiceImpl,
    InvalidTimeRangeError,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def get_workspace_context(request: Request) -> tuple[str, str | None, str | None]:
    workspace_id = getattr(request.state, "org_id", None)
    user_id = getattr(request.state, "user_id", None)
    user_role = getattr(request.state, "user_role", None)
    if not workspace_id:
        raise HTTPException(status_code=401, detail="Missing workspace context")
    return workspace_id, user_id, user_role


@router.get("/overview", response_model=DashboardOverviewResponse)
async def get_overview(
    request: Request,
    range: str | None = Query(default=None, alias="range"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    try:
        return await service.get_overview(workspace_id, range)
    except InvalidTimeRangeError as e:
        raise HTTPException(status_code=400, detail=f"Unsupported time range '{e}'")


@router.get("/spend-trend", response_model=SpendTrendResponse)
async def get_spend_trend(
    request: Request,
    years: list[int] | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    return await service.get_spend_trend(workspace_id, years)


@router.get("/needs-attention", response_model=NeedsAttentionResponse)
async def get_needs_attention(request: Request, db: AsyncSession = Depends(get_db)):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    return await service.get_needs_attention(workspace_id)


@router.get("/spend-by-category", response_model=SpendByCategoryResponse)
async def get_spend_by_category(
    request: Request,
    range: str | None = Query(default=None, alias="range"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    try:
        return await service.get_spend_by_category(workspace_id, range)
    except InvalidTimeRangeError as e:
        raise HTTPException(status_code=400, detail=f"Unsupported time range '{e}'")


@router.get("/time-ranges", response_model=TimeRangesResponse)
async def get_time_ranges(request: Request, db: AsyncSession = Depends(get_db)):
    get_workspace_context(request)
    service = DashboardServiceImpl(db)
    return service.get_time_ranges()


@router.get("/addressability", response_model=AddressabilityResponse)
async def get_addressability(
    request: Request,
    range: str | None = Query(default=None, alias="range"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    try:
        return await service.get_addressability(workspace_id, range)
    except InvalidTimeRangeError as e:
        raise HTTPException(status_code=400, detail=f"Unsupported time range '{e}'")


@router.get("/supplier-concentration", response_model=SupplierConcentrationResponse)
async def get_supplier_concentration(
    request: Request,
    range: str | None = Query(default=None, alias="range"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    try:
        return await service.get_supplier_concentration(workspace_id, range)
    except InvalidTimeRangeError as e:
        raise HTTPException(status_code=400, detail=f"Unsupported time range '{e}'")


@router.get("/tail-spend-drivers", response_model=TailSpendDriversResponse)
async def get_tail_spend_drivers(
    request: Request,
    range: str | None = Query(default=None, alias="range"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = DashboardServiceImpl(db)
    try:
        return await service.get_tail_spend_drivers(workspace_id, range)
    except InvalidTimeRangeError as e:
        raise HTTPException(status_code=400, detail=f"Unsupported time range '{e}'")
