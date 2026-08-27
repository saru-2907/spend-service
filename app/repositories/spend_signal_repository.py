from typing import List, Optional
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import SpendSignal
from app.repositories.base_repository import BaseRepository


class SpendSignalRepository(BaseRepository[SpendSignal]):
    def __init__(self, session: AsyncSession):
        super().__init__(SpendSignal, session)

    async def find_one_in_workspace(
        self, workspace_id: str, signal_id: str
    ) -> Optional[SpendSignal]:
        stmt = select(SpendSignal).where(
            SpendSignal.id == signal_id,
            SpendSignal.workspace_id == workspace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_related_to_scope(
        self, workspace_id: str, scope_type: str, scope_id: str
    ) -> List[SpendSignal]:
        stmt = (
            select(SpendSignal)
            .where(
                SpendSignal.workspace_id == workspace_id,
                SpendSignal.status.in_(["OPEN", "REVIEWED"]),
                SpendSignal.scope_type == scope_type,
                SpendSignal.scope_id == scope_id,
            )
            .order_by(SpendSignal.triggered_at.desc())
            .limit(5)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


    async def find_queue(
        self,
        workspace_id: str,
        status: Optional[List[str]] = None,
        signal_type: Optional[List[str]] = None,
        search: Optional[str] = None,
    ) -> List[SpendSignal]:
        stmt = select(SpendSignal).where(SpendSignal.workspace_id == workspace_id)
        if status:
            stmt = stmt.where(SpendSignal.status.in_(status))
        if signal_type:
            stmt = stmt.where(SpendSignal.signal_type.in_(signal_type))
        if search:
            like = f"%{search.lower()}%"
            stmt = stmt.where(
                func.lower(SpendSignal.title).like(like)
                | func.lower(SpendSignal.scope_name).like(like)
            )
        stmt = stmt.order_by(SpendSignal.triggered_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_status(self, workspace_id: str) -> dict[str, int]:
        stmt = (
            select(SpendSignal.status, func.count(SpendSignal.id))  # pylint: disable=not-callable
            .where(SpendSignal.workspace_id == workspace_id)
            .group_by(SpendSignal.status)
        )
        result = await self.session.execute(stmt)
        return {s: c for s, c in result.all()}