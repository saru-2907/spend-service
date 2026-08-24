from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SupplierMergeSuggestion
from app.repositories.base_repository import BaseRepository


class SupplierMergeSuggestionRepository(BaseRepository[SupplierMergeSuggestion]):
    def __init__(self, session: AsyncSession):
        super().__init__(SupplierMergeSuggestion, session)

    async def find_filtered(
        self,
        status: Optional[str] = None,
        min_score: Optional[Decimal] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SupplierMergeSuggestion]:
        """
        Returns merge suggestions filtered in SQL, strongest match first.
        """
        stmt = select(SupplierMergeSuggestion)
        if status:
            stmt = stmt.where(SupplierMergeSuggestion.status == status)
        if min_score is not None:
            stmt = stmt.where(SupplierMergeSuggestion.similarity_score >= min_score)
        stmt = (
            stmt.order_by(SupplierMergeSuggestion.similarity_score.desc())
            .offset(skip)
            .limit(take)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
