from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SpendSignal
from app.repositories.base_repository import BaseRepository


class SpendSignalRepository(BaseRepository[SpendSignal]):
    def __init__(self, session: AsyncSession):
        super().__init__(SpendSignal, session)

    async def find_filtered(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        signal_type: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SpendSignal]:
        """
        Returns signals filtered in SQL, newest first.
        """
        stmt = select(SpendSignal)
        if status:
            stmt = stmt.where(SpendSignal.status == status)
        if severity:
            stmt = stmt.where(SpendSignal.severity == severity)
        if signal_type:
            stmt = stmt.where(SpendSignal.signal_type == signal_type)
        stmt = stmt.order_by(SpendSignal.triggered_at.desc()).offset(skip).limit(take)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_deduplication_key(self, key: str) -> Optional[SpendSignal]:
        """
        Signals carry a deduplication key so a repeated spike does not raise
        a second alert for the same condition.
        """
        stmt = select(SpendSignal).where(SpendSignal.deduplication_key == key)
        result = await self.session.execute(stmt)
        return result.scalars().first()
