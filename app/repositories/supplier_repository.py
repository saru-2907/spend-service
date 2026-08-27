from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Supplier
from app.repositories.base_repository import BaseRepository

class SupplierRepository(BaseRepository[Supplier]):
    def __init__(self, session: AsyncSession):
        super().__init__(Supplier, session)

    async def count_by_status(self, workspace_id: str, status: str) -> int:
        stmt = select(func.count(Supplier.id)).where(  # pylint: disable=not-callable
            Supplier.workspace_id == workspace_id,
            Supplier.status == status,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def find_all_by_workspace(self, workspace_id: str) -> List[Supplier]:
        stmt = (
            select(Supplier)
            .where(Supplier.workspace_id == workspace_id)
            .order_by(Supplier.display_name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
