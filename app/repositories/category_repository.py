from typing import List, Optional
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Category
from app.repositories.base_repository import BaseRepository

class CategoryRepository(BaseRepository[Category]):
    def __init__(self, session: AsyncSession):
        super().__init__(Category, session)

    async def find_all_by_workspace(self, workspace_id: str) -> List[Category]:
        stmt = (
            select(Category)
            .where(Category.workspace_id == workspace_id)
            .order_by(Category.level, Category.display_order, Category.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_one_in_workspace(
        self, workspace_id: str, category_id: str
    ) -> Optional[Category]:
        stmt = select(Category).where(
            Category.id == category_id,
            Category.workspace_id == workspace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_code(self, workspace_id: str, code: str) -> Optional[Category]:
        stmt = select(Category).where(
            Category.workspace_id == workspace_id,
            func.lower(Category.code) == code.lower(),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_children(
        self, workspace_id: str, parent_category_id: str
    ) -> List[Category]:
        stmt = select(Category).where(
            Category.workspace_id == workspace_id,
            Category.parent_category_id == parent_category_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_status(self, workspace_id: str) -> dict[str, int]:
        stmt = (
            select(Category.status, func.count(Category.id))  # pylint: disable=not-callable
            .where(Category.workspace_id == workspace_id)
            .group_by(Category.status)
        )
        result = await self.session.execute(stmt)
        return {status: count for status, count in result.all()}