from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Transaction
from app.repositories.base_repository import BaseRepository


class TransactionRepository(BaseRepository[Transaction]):
    def __init__(self, session: AsyncSession):
        super().__init__(Transaction, session)

    async def count_by_category(self, workspace_id: str, category_id: str) -> int:
        stmt = select(func.count(Transaction.id)).where(  # pylint: disable=not-callable
            Transaction.workspace_id == workspace_id,
            Transaction.category_id == category_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
