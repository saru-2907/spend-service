from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.core.deps import get_workspace_context
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryImpactPreview,
    CategoryTreeNode,
    TaxonomySummary,
)
from app.service_impl.taxonomy_service_impl import (
    TaxonomyServiceImpl,
    CategoryNotFoundError,
    DuplicateCategoryCodeError,
    CategoryCycleError,
)

router = APIRouter(prefix="/spend/taxonomy", tags=["Taxonomy Governance"])


def require_spend_owner(user_role: str | None):
    if user_role != "SPEND_OWNER":
        raise HTTPException(
            status_code=403, detail="Only the Spend Owner may modify taxonomy."
        )


@router.get("/tree", response_model=list[CategoryTreeNode])
async def get_tree(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = TaxonomyServiceImpl(db)
    try:
        return await service.get_tree(workspace_id)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to load taxonomy tree metrics")

@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, user_id, user_role = context
    # require_spend_owner(user_role)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.create_category(workspace_id, payload, user_id)
    except DuplicateCategoryCodeError as e:
        raise HTTPException(status_code=409, detail=f"Category code '{e}' already exists")
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Parent category not found")


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, user_id, user_role = context
    # require_spend_owner(user_role)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.update_category(workspace_id, category_id, payload, user_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")
    except CategoryCycleError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/categories/{category_id}/deactivate", response_model=CategoryResponse)
async def deactivate_category(
    category_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, user_id, user_role = context
    # require_spend_owner(user_role)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.deactivate_category(workspace_id, category_id, user_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")


@router.get("/categories/{category_id}/impact-preview", response_model=CategoryImpactPreview)
async def impact_preview(
    category_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = TaxonomyServiceImpl(db)
    try:
        return await service.get_impact_preview(workspace_id, category_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")


@router.get("/summary", response_model=TaxonomySummary)
async def get_summary(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = TaxonomyServiceImpl(db)
    try:
        return await service.get_summary(workspace_id)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to load taxonomy summary")