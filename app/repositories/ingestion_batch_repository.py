from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import IngestionBatch
from app.repositories.base_repository import BaseRepository

class IngestionBatchRepository(BaseRepository[IngestionBatch]):
    def __init__(self, session: AsyncSession):
        super().__init__(IngestionBatch, session)
