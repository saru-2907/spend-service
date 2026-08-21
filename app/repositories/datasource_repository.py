from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import DataSource
from app.repositories.base_repository import BaseRepository

class DataSourceRepository(BaseRepository[DataSource]):
    def __init__(self, session: AsyncSession):
        super().__init__(DataSource, session)
