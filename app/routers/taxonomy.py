from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryTreeNode,
    CategoryImpactPreview,
)
from app.service_impl.taxonomy_service_impl import (
    TaxonomyServiceImpl,
    CategoryNotFoundError,
    DuplicateCategoryCodeError,
    CategoryCycleError,
)

router = APIRouter(prefix="/spend/taxonomy", tags=["Taxonomy Governance"])


def get_workspace_context(request: Request) -> tuple[str, str | None, str | None]:
    workspace_id = getattr(request.state, "org_id", None)
    user_id = getattr(request.state, "user_id", None)
    user_role = getattr(request.state, "user_role", None)
    if not workspace_id:
        raise HTTPException(status_code=401, detail="Missing workspace context")
    return workspace_id, user_id, user_role


def require_spend_owner(user_role: str | None):
    if user_role != "SPEND_OWNER":
        raise HTTPException(
            status_code=403, detail="Only the Spend Owner may modify taxonomy."
        )


@router.get("/tree", response_model=list[CategoryTreeNode])
async def get_taxonomy_tree(request: Request, db: AsyncSession = Depends(get_db)):
    workspace_id, _, _ = get_workspace_context(request)
    service = TaxonomyServiceImpl(db)
    return await service.get_tree(workspace_id)


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate, request: Request, db: AsyncSession = Depends(get_db)
):
    workspace_id, user_id, user_role = get_workspace_context(request)
    require_spend_owner(user_role)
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
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id, user_role = get_workspace_context(request)
    require_spend_owner(user_role)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.update_category(workspace_id, category_id, payload, user_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")
    except CategoryCycleError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/categories/{category_id}/deactivate", response_model=CategoryResponse)
async def deactivate_category(
    category_id: str, request: Request, db: AsyncSession = Depends(get_db)
):
    workspace_id, user_id, user_role = get_workspace_context(request)
    require_spend_owner(user_role)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.deactivate_category(workspace_id, category_id, user_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")


@router.get("/categories/{category_id}/impact-preview", response_model=CategoryImpactPreview)
async def impact_preview(
    category_id: str, request: Request, db: AsyncSession = Depends(get_db)
):
    workspace_id, _, _ = get_workspace_context(request)
    service = TaxonomyServiceImpl(db)
    try:
        return await service.get_impact_preview(workspace_id, category_id)
    except CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found")