from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SourcingOpportunity
from app.repositories.base_repository import BaseRepository


class SourcingOpportunityRepository(BaseRepository[SourcingOpportunity]):
    def __init__(self, session: AsyncSession):
        super().__init__(SourcingOpportunity, session)

    async def find_filtered(
        self,
        status: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SourcingOpportunity]:
        """
        Returns opportunities filtered in SQL, so pagination stays correct
        and unmatched rows are never loaded into memory.
        """
        stmt = select(SourcingOpportunity)
        if status:
            stmt = stmt.where(SourcingOpportunity.status == status)
        stmt = stmt.offset(skip).limit(take)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
