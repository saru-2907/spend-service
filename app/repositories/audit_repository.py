from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import AuditEvent
from app.repositories.base_repository import BaseRepository
from app.core.ids import generate_id


class AuditRepository(BaseRepository[AuditEvent]):
    def __init__(self, session: AsyncSession):
        super().__init__(AuditEvent, session)

    async def log(
        self,
        workspace_id: str,
        event_type: str,
        object_type: str,
        object_id: str,
        actor_id: Optional[str],
        actor_role: Optional[str],
        previous_value: Optional[str] = None,
        new_value: Optional[str] = None,
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> AuditEvent:

        data = {
            "id": generate_id(),
            "workspace_id": workspace_id,
            "actor_id": actor_id,
            "actor_role": actor_role,
            "event_type": event_type,
            "object_type": object_type,
            "object_id": object_id,
            "previous_value": previous_value,
            "new_value": new_value,
            "reason": reason,
            "correlation_id": correlation_id,
        }
        return await self.create(data)