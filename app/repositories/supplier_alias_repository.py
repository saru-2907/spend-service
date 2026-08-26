from typing import Optional, List
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import SupplierAlias
from app.repositories.base_repository import BaseRepository


class SupplierAliasRepository(BaseRepository[SupplierAlias]):
    def __init__(self, session: AsyncSession):
        super().__init__(SupplierAlias, session)

    async def find_all_by_workspace(self, workspace_id: str) -> List[SupplierAlias]:
        stmt = select(SupplierAlias).where(SupplierAlias.workspace_id == workspace_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_supplier_and_raw_name(
        self, workspace_id: str, supplier_id: str, raw_name: str
    ) -> Optional[SupplierAlias]:
        stmt = select(SupplierAlias).where(
            SupplierAlias.workspace_id == workspace_id,
            SupplierAlias.supplier_id == supplier_id,
            func.lower(SupplierAlias.raw_name) == raw_name.lower(),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()