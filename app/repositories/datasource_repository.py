from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import DataSource
from app.repositories.base_repository import BaseRepository


class DataSourceRepository(BaseRepository[DataSource]):
    def __init__(self, session: AsyncSession):
        super().__init__(DataSource, session)

    async def find_all_by_workspace(self, workspace_id: str) -> List[DataSource]:
        stmt = select(DataSource).where(DataSource.workspace_id == workspace_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())