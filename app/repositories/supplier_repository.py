from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Supplier
from app.repositories.base_repository import BaseRepository


class SupplierRepository(BaseRepository[Supplier]):
    def __init__(self, session: AsyncSession):
        super().__init__(Supplier, session)

    async def find_all_by_workspace(self, workspace_id: str) -> List[Supplier]:
        stmt = select(Supplier).where(Supplier.workspace_id == workspace_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
        
    async def find_one_in_workspace(
        self, workspace_id: str, supplier_id: str
    ) -> Optional[Supplier]:
        stmt = select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.workspace_id == workspace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()