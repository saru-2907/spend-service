import json
from typing import Any, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SourcingOpportunity
from app.repositories.sourcing_opportunity_repository import SourcingOpportunityRepository
from app.schemas.sourcing_opportunity import (
    SourcingOpportunityResponse,
    SourcingOpportunityUpdate,
)
from app.services.sourcing_service import SourcingService


def _dump_json(value: Any) -> Any:
    """
    Inverse of _parse_json: JSON columns are String, so a dict coming from the
    request body has to be encoded before it is written back.
    """
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return value


def _parse_json(value: Any) -> Any:
    """
    JSON columns are stored as strings by the ORM model, but the response
    schema expects a dict. Decode when possible, otherwise pass through.
    """
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


class SourcingServiceImpl(SourcingService):
    """
    Concrete implementation of the SourcingService interface.
    """

    def __init__(self, session: AsyncSession):
        self.repository = SourcingOpportunityRepository(session)

    def _to_response(self, row: SourcingOpportunity) -> SourcingOpportunityResponse:
        """
        Build the response from a plain dict so the ORM's Column[...] descriptor
        types do not leak into the schema constructor.
        """
        payload: dict[str, Any] = {
            "id": row.id,
            "workspace_id": row.workspace_id,
            "title": row.title,
            "category_id": row.category_id,
            "originating_signal_id": row.originating_signal_id,
            "status": row.status,
            "owner": row.owner,
            "original_snapshot": _parse_json(row.original_snapshot),
            "current_metrics": _parse_json(row.current_metrics),
            "notes": row.notes,
        }
        return SourcingOpportunityResponse.model_validate(payload)

    async def list_opportunities(
        self,
        status: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SourcingOpportunityResponse]:
        rows = await self.repository.find_filtered(status=status, skip=skip, take=take)
        return [self._to_response(row) for row in rows]

    async def get_opportunity(
        self, opportunity_id: str
    ) -> Optional[SourcingOpportunityResponse]:
        row = await self.repository.find_by_id(opportunity_id)
        return self._to_response(row) if row else None

    async def update_opportunity(
        self, opportunity_id: str, payload: SourcingOpportunityUpdate
    ) -> Optional[SourcingOpportunityResponse]:
        row = await self.repository.find_by_id(opportunity_id)
        if not row:
            return None

        # exclude_unset keeps a partial update partial: fields the caller did
        # not send are left untouched rather than overwritten with None.
        data = payload.model_dump(exclude_unset=True)
        if not data:
            return self._to_response(row)

        data = {key: _dump_json(value) for key, value in data.items()}
        updated = await self.repository.update(opportunity_id, data)
        return self._to_response(updated)
