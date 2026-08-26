from datetime import datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import IngestionBatch
from app.repositories.base_repository import BaseRepository

class IngestionBatchRepository(BaseRepository[IngestionBatch]):
    def __init__(self, session: AsyncSession):
        super().__init__(IngestionBatch, session)

    async def count_reconciliation_exceptions(self, workspace_id: str) -> int:
        stmt = select(func.count(IngestionBatch.id)).where(  # pylint: disable=not-callable
            IngestionBatch.workspace_id == workspace_id,
            IngestionBatch.reconciliation_variance != 0,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def latest_completed_at(self, workspace_id: str) -> Optional[datetime]:
        stmt = select(func.max(IngestionBatch.completed_at)).where(
            IngestionBatch.workspace_id == workspace_id
        )
        result = await self.session.execute(stmt)
        return result.scalar()
