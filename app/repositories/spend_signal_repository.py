from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SpendSignal
from app.repositories.base_repository import BaseRepository


class SpendSignalRepository(BaseRepository[SpendSignal]):
    def __init__(self, session: AsyncSession):
        super().__init__(SpendSignal, session)

    async def count_by_status(self, workspace_id: str, status: str) -> int:
        stmt = select(func.count(SpendSignal.id)).where(  # pylint: disable=not-callable
            SpendSignal.workspace_id == workspace_id,
            SpendSignal.status == status,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
