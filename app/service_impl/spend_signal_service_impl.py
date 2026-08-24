import json
from datetime import datetime, timezone
from typing import Any, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SpendSignal
from app.repositories.spend_signal_repository import SpendSignalRepository
from app.schemas.spend_signal import SpendSignalResponse
from app.services.spend_signal_service import SpendSignalService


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


class SpendSignalServiceImpl(SpendSignalService):
    """
    Concrete implementation of the SpendSignalService interface.
    """

    def __init__(self, session: AsyncSession):
        self.repository = SpendSignalRepository(session)

    def _to_response(self, row: SpendSignal) -> SpendSignalResponse:
        payload: dict[str, Any] = {
            "id": row.id,
            "workspace_id": row.workspace_id,
            "signal_type": row.signal_type,
            "scope_type": row.scope_type,
            "scope_id": row.scope_id,
            "scope_name": row.scope_name,
            "status": row.status,
            "severity": row.severity,
            "title": row.title,
            "summary": row.summary,
            "evidence": _parse_json(row.evidence),
            "metric_snapshot": _parse_json(row.metric_snapshot),
            "current_value": row.current_value,
            "comparison_value": row.comparison_value,
            "evaluation_window_start": row.evaluation_window_start,
            "evaluation_window_end": row.evaluation_window_end,
            "deduplication_key": row.deduplication_key,
            "policy_snapshot": _parse_json(row.policy_snapshot),
            "assigned_to": row.assigned_to,
            "resolved_at": row.resolved_at,
            "resolved_by": row.resolved_by,
            "resolution_reason": row.resolution_reason,
            "resolution_notes": row.resolution_notes,
            "converted_opportunity_id": row.converted_opportunity_id,
            "triggered_at": row.triggered_at,
        }
        return SpendSignalResponse.model_validate(payload)

    async def list_signals(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        signal_type: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SpendSignalResponse]:
        rows = await self.repository.find_filtered(
            status=status,
            severity=severity,
            signal_type=signal_type,
            skip=skip,
            take=take,
        )
        return [self._to_response(row) for row in rows]

    async def get_signal(self, signal_id: str) -> Optional[SpendSignalResponse]:
        row = await self.repository.find_by_id(signal_id)
        return self._to_response(row) if row else None

    async def resolve_signal(
        self,
        signal_id: str,
        resolved_by: str,
        resolution_reason: Optional[str] = None,
        resolution_notes: Optional[str] = None,
    ) -> Optional[SpendSignalResponse]:
        row = await self.repository.find_by_id(signal_id)
        if not row:
            return None
        updated = await self.repository.update(
            signal_id,
            {
                "status": "RESOLVED",
                "resolved_by": resolved_by,
                # Columns are TIMESTAMP WITHOUT TIME ZONE, so compute UTC then
                # drop tzinfo — asyncpg rejects aware datetimes for naive columns.
                "resolved_at": datetime.now(timezone.utc).replace(tzinfo=None),
                "resolution_reason": resolution_reason,
                "resolution_notes": resolution_notes,
            },
        )
        return self._to_response(updated)
