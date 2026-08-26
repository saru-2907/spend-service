from typing import Optional, List, cast

from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult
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

    async def aggregate_by_category(self, workspace_id: str) -> dict[str, dict]:
        """
        One query, grouped by category — avoids an N+1 query per row when
        rendering the taxonomy table with per-category transaction counts
        and spend totals.
        """
        stmt = (
            select(
                Transaction.category_id,
                func.count(Transaction.id),  # pylint: disable=not-callable
                func.coalesce(func.sum(Transaction.reporting_amount), 0),  # pylint: disable=not-callable
            )
            .where(
                Transaction.workspace_id == workspace_id,
                Transaction.category_id.isnot(None),
            )
            .group_by(Transaction.category_id)
        )
        result = await self.session.execute(stmt)
        return {
            str(category_id): {
                "transaction_count": count,
                "spend_amount": float(spend),
            }
            for category_id, count, spend in result.all()
        }

    async def total_classified_spend(self, workspace_id: str) -> float:
        stmt = select(  # pylint: disable=not-callable
            func.coalesce(func.sum(Transaction.reporting_amount), 0)
        ).where(
            Transaction.workspace_id == workspace_id,
            Transaction.category_id.isnot(None),
        )
        result = await self.session.execute(stmt)
        return float(result.scalar() or 0)

    async def find_all_by_workspace(self, workspace_id: str) -> List[Transaction]:
        stmt = select(Transaction).where(Transaction.workspace_id == workspace_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_one_in_workspace(
        self, workspace_id: str, transaction_id: str
    ) -> Optional[Transaction]:
        stmt = select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.workspace_id == workspace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_unresolved_by_raw_name(
        self, workspace_id: str, raw_name: str
    ) -> List[Transaction]:
        stmt = select(Transaction).where(
            Transaction.workspace_id == workspace_id,
            Transaction.normalized_supplier_id.is_(None),
            func.lower(Transaction.raw_supplier_name) == raw_name.lower(),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def bulk_set_supplier(
        self, workspace_id: str, transaction_ids: List[str], supplier_id: str
    ) -> int:
        if not transaction_ids:
            return 0
        stmt = (
            update(Transaction)
            .where(
                Transaction.workspace_id == workspace_id,
                Transaction.id.in_(transaction_ids),
            )
            .values(normalized_supplier_id=supplier_id)
        )
        result = await self.session.execute(stmt)
        await self.session.commit()
        return cast(CursorResult, result).rowcount or 0

    async def find_latest_posting_date(self, workspace_id: str):
        stmt = (
            select(Transaction.posting_date)
            .where(Transaction.workspace_id == workspace_id)
            .order_by(Transaction.posting_date.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()