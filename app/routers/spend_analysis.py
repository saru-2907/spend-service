from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.spend_analysis import (
    AddressabilityDetailedResponse,
    ByCategoryResponse,
    ByOrganizationResponse,
    BySupplierResponse,
    MonthlyTrendResponse,
    SpendAnalysisFiltersResponse,
    SpendAnalysisOverviewResponse,
    TopCategoriesResponse,
    TopSuppliersResponse,
    TrustContextResponse,
)
from app.service_impl.spend_analysis_service_impl import (
    DEFAULT_TOP_N,
    SpendAnalysisServiceImpl,
)

router = APIRouter(prefix="/spend-analysis", tags=["Spend Analysis"])


def get_workspace_context(request: Request) -> tuple[str, str | None, str | None]:
    workspace_id = getattr(request.state, "org_id", None)
    user_id = getattr(request.state, "user_id", None)
    user_role = getattr(request.state, "user_role", None)
    if not workspace_id:
        raise HTTPException(status_code=401, detail="Missing workspace context")
    return workspace_id, user_id, user_role


@router.get("/overview", response_model=SpendAnalysisOverviewResponse)
async def get_overview(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_overview(workspace_id, start_date, end_date)


@router.get("/trust-context", response_model=TrustContextResponse)
async def get_trust_context(request: Request, db: AsyncSession = Depends(get_db)):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_trust_context(workspace_id)


@router.get("/monthly-trend", response_model=MonthlyTrendResponse)
async def get_monthly_trend(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_monthly_trend(workspace_id, start_date, end_date)


@router.get("/top-categories", response_model=TopCategoriesResponse)
async def get_top_categories(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    limit: int = Query(default=DEFAULT_TOP_N, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_top_categories(workspace_id, start_date, end_date, limit)


@router.get("/top-suppliers", response_model=TopSuppliersResponse)
async def get_top_suppliers(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    limit: int = Query(default=DEFAULT_TOP_N, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_top_suppliers(workspace_id, start_date, end_date, limit)


@router.get("/addressability", response_model=AddressabilityDetailedResponse)
async def get_addressability(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_addressability(workspace_id, start_date, end_date)


@router.get("/filters", response_model=SpendAnalysisFiltersResponse)
async def get_filters(request: Request, db: AsyncSession = Depends(get_db)):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_filters(workspace_id)


@router.get("/by-category", response_model=ByCategoryResponse)
async def get_by_category(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_by_category(workspace_id, start_date, end_date)


@router.get("/by-supplier", response_model=BySupplierResponse)
async def get_by_supplier(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_by_supplier(workspace_id, start_date, end_date)


@router.get("/by-organization", response_model=ByOrganizationResponse)
async def get_by_organization(
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _, _ = get_workspace_context(request)
    service = SpendAnalysisServiceImpl(db)
    return await service.get_by_organization(workspace_id, start_date, end_date)
