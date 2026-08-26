from sqlalchemy.ext.asyncio import AsyncSession
from app.models import SourcingOpportunity
from app.repositories.base_repository import BaseRepository


class SourcingOpportunityRepository(BaseRepository[SourcingOpportunity]):
    def __init__(self, session: AsyncSession):
        super().__init__(SourcingOpportunity, session)