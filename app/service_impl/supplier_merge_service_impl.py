from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SupplierMergeSuggestion
from app.repositories.supplier_merge_suggestion_repository import (
    SupplierMergeSuggestionRepository,
)
from app.schemas.supplier_merge_suggestion import (
    SupplierMergeSuggestionDecision,
    SupplierMergeSuggestionResponse,
)
from app.services.supplier_merge_service import SupplierMergeService

ALLOWED_DECISIONS = {"APPROVED", "REJECTED", "PENDING"}


class SupplierMergeServiceImpl(SupplierMergeService):
    """
    Concrete implementation of the SupplierMergeService interface.
    """

    def __init__(self, session: AsyncSession):
        self.repository = SupplierMergeSuggestionRepository(session)

    def _to_response(
        self, row: SupplierMergeSuggestion
    ) -> SupplierMergeSuggestionResponse:
        payload: dict[str, Any] = {
            "id": row.id,
            "workspace_id": row.workspace_id,
            "supplier_id_1": row.supplier_id_1,
            "supplier_id_2": row.supplier_id_2,
            "similarity_score": row.similarity_score,
            "status": row.status,
            "reason": row.reason,
            "updated_at": row.updated_at,
            "updated_by": row.updated_by,
        }
        return SupplierMergeSuggestionResponse.model_validate(payload)

    async def list_suggestions(
        self,
        status: Optional[str] = None,
        min_score: Optional[Decimal] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SupplierMergeSuggestionResponse]:
        rows = await self.repository.find_filtered(
            status=status, min_score=min_score, skip=skip, take=take
        )
        return [self._to_response(row) for row in rows]

    async def get_suggestion(
        self, suggestion_id: str
    ) -> Optional[SupplierMergeSuggestionResponse]:
        row = await self.repository.find_by_id(suggestion_id)
        return self._to_response(row) if row else None

    async def decide_suggestion(
        self, suggestion_id: str, payload: SupplierMergeSuggestionDecision
    ) -> Optional[SupplierMergeSuggestionResponse]:
        if payload.status not in ALLOWED_DECISIONS:
            raise ValueError(
                f"status must be one of {sorted(ALLOWED_DECISIONS)}, got {payload.status!r}"
            )

        row = await self.repository.find_by_id(suggestion_id)
        if not row:
            return None

        updated = await self.repository.update(
            suggestion_id,
            {
                "status": payload.status,
                "updated_by": payload.updated_by,
                "reason": payload.reason if payload.reason is not None else row.reason,
                # Column is TIMESTAMP WITHOUT TIME ZONE, so drop tzinfo.
                "updated_at": datetime.now(timezone.utc).replace(tzinfo=None),
            },
        )
        return self._to_response(updated)
