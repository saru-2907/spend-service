from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.classification import (
    ClassificationRuleResponse,
    ClassificationRuleUpdate,
)
from app.service_impl.configuration_service_impl import ConfigurationServiceImpl
from app.services.configuration_service import ConfigurationService

# Global business configuration owned by this module. The /classification
# prefix belongs to the classification module, so rules are exposed here.
router = APIRouter(
    prefix="/api/v1/spend/configuration",
    tags=["Business Configuration"],
)


def get_configuration_service(
    db: AsyncSession = Depends(get_db),
) -> ConfigurationService:
    """
    Dependency that builds the service with a request-scoped DB session.
    """
    return ConfigurationServiceImpl(db)


@router.get("/rules", response_model=List[ClassificationRuleResponse])
async def list_rules(
    status: Optional[str] = Query(None, description="Filter by status, e.g. ACTIVE"),
    target_category_id: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    take: int = Query(50, ge=1, le=200),
    service: ConfigurationService = Depends(get_configuration_service),
) -> List[ClassificationRuleResponse]:
    return await service.list_rules(
        status=status,
        target_category_id=target_category_id,
        skip=skip,
        take=take,
    )


@router.get("/rules/{rule_id}", response_model=ClassificationRuleResponse)
async def get_rule(
    rule_id: str,
    service: ConfigurationService = Depends(get_configuration_service),
) -> ClassificationRuleResponse:
    rule = await service.get_rule(rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Classification rule not found")
    return rule


@router.patch("/rules/{rule_id}", response_model=ClassificationRuleResponse)
async def update_rule(
    rule_id: str,
    payload: ClassificationRuleUpdate,
    service: ConfigurationService = Depends(get_configuration_service),
) -> ClassificationRuleResponse:
    try:
        rule = await service.update_rule(rule_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not rule:
        raise HTTPException(status_code=404, detail="Classification rule not found")
    return rule
