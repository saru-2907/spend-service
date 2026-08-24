import json
from datetime import datetime, timezone
from typing import Any, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ClassificationRule
from app.repositories.classification_rule_repository import (
    ClassificationRuleRepository,
)
from app.schemas.classification import (
    ClassificationRuleResponse,
    ClassificationRuleUpdate,
)
from app.services.configuration_service import ConfigurationService

ALLOWED_STATUSES = {"ACTIVE", "INACTIVE", "DRAFT"}


def _dump_json(value: Any) -> Any:
    """
    JSON columns are String, so a dict from the request body must be encoded.
    """
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return value


def _parse_json(value: Any) -> Any:
    """
    Decode a JSON string column back into a dict for the response schema.
    """
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


class ConfigurationServiceImpl(ConfigurationService):
    """
    Concrete implementation of the ConfigurationService interface.
    """

    def __init__(self, session: AsyncSession):
        self.repository = ClassificationRuleRepository(session)

    def _to_response(self, row: ClassificationRule) -> ClassificationRuleResponse:
        payload: dict[str, Any] = {
            "id": row.id,
            "workspace_id": row.workspace_id,
            "name": row.name,
            "priority": row.priority,
            "conditions": _parse_json(row.conditions),
            "target_category_id": row.target_category_id,
            "status": row.status,
            "version": row.version,
            "effective_from": row.effective_from,
            "created_by": row.created_by,
            "updated_by": row.updated_by,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        return ClassificationRuleResponse.model_validate(payload)

    async def list_rules(
        self,
        status: Optional[str] = None,
        target_category_id: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[ClassificationRuleResponse]:
        rows = await self.repository.find_filtered(
            status=status,
            target_category_id=target_category_id,
            skip=skip,
            take=take,
        )
        return [self._to_response(row) for row in rows]

    async def get_rule(self, rule_id: str) -> Optional[ClassificationRuleResponse]:
        row = await self.repository.find_by_id(rule_id)
        return self._to_response(row) if row else None

    async def update_rule(
        self, rule_id: str, payload: ClassificationRuleUpdate
    ) -> Optional[ClassificationRuleResponse]:
        data = payload.model_dump(exclude_unset=True)

        status = data.get("status")
        if status is not None and status not in ALLOWED_STATUSES:
            raise ValueError(
                f"status must be one of {sorted(ALLOWED_STATUSES)}, got {status!r}"
            )

        priority = data.get("priority")
        if priority is not None and priority < 0:
            raise ValueError("priority must be zero or greater")

        row = await self.repository.find_by_id(rule_id)
        if not row:
            return None
        if not data:
            return self._to_response(row)

        data = {key: _dump_json(value) for key, value in data.items()}

        # A rule change is auditable: bump the version and stamp the edit time.
        # Column is TIMESTAMP WITHOUT TIME ZONE, so drop tzinfo.
        current_version: Any = row.version
        data["version"] = (current_version or 0) + 1
        data["updated_at"] = datetime.now(timezone.utc).replace(tzinfo=None)

        updated = await self.repository.update(rule_id, data)
        return self._to_response(updated)
