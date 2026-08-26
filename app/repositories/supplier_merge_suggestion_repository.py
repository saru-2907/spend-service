from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SupplierMergeSuggestion
from app.repositories.base_repository import BaseRepository


class SupplierMergeSuggestionRepository(BaseRepository[SupplierMergeSuggestion]):
    def __init__(self, session: AsyncSession):
        super().__init__(SupplierMergeSuggestion, session)

    async def count_by_status(self, workspace_id: str, status: str) -> int:
        stmt = select(func.count(SupplierMergeSuggestion.id)).where(  # pylint: disable=not-callable
            SupplierMergeSuggestion.workspace_id == workspace_id,
            SupplierMergeSuggestion.status == status,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
