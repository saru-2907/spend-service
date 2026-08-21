from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import ExchangeRate
from app.repositories.base_repository import BaseRepository

class ExchangeRateRepository(BaseRepository[ExchangeRate]):
    def __init__(self, session: AsyncSession):
        super().__init__(ExchangeRate, session)
