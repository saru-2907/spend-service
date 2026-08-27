from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import DataSource
from app.repositories.base_repository import BaseRepository

class DataSourceRepository(BaseRepository[DataSource]):
    def __init__(self, session: AsyncSession):
        super().__init__(DataSource, session)

    async def count_by_status(self, workspace_id: str, status: str) -> int:
        stmt = select(func.count(DataSource.id)).where(  # pylint: disable=not-callable
            DataSource.workspace_id == workspace_id,
            DataSource.status == status,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def count_by_workspace(self, workspace_id: str) -> int:
        stmt = select(func.count(DataSource.id)).where(  # pylint: disable=not-callable
            DataSource.workspace_id == workspace_id
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
