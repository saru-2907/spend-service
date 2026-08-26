from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Select, case, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Supplier, Transaction
from app.repositories.base_repository import BaseRepository

# DASH-002: governed dashboard calculations (Total Spend, Classification
# Coverage, and every other aggregate below) must not include rejected/
# non-canonical rows. Every row is still stored regardless of validity -
# this is the query-time filter that keeps them out of the governed scope.
CANONICAL_DATA_QUALITY_STATUS = "CLEAN"


class TransactionRepository(BaseRepository[Transaction]):
    def __init__(self, session: AsyncSession):
        super().__init__(Transaction, session)

    @staticmethod
    def _apply_date_range(
        stmt: Select,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> Select:
        if start_date is not None:
            stmt = stmt.where(Transaction.posting_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(Transaction.posting_date <= end_date)
        return stmt

    @staticmethod
    def _canonical_only(stmt: Select) -> Select:
        return stmt.where(Transaction.data_quality_status == CANONICAL_DATA_QUALITY_STATUS)

    async def count_by_category(self, workspace_id: str, category_id: str) -> int:
        stmt = select(func.count(Transaction.id)).where(  # pylint: disable=not-callable
            Transaction.workspace_id == workspace_id,
            Transaction.category_id == category_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def sum_reporting_amount(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        absolute: bool = False,
    ) -> Decimal:
        amount_col = (
            func.abs(Transaction.reporting_amount) if absolute else Transaction.reporting_amount
        )
        stmt = select(func.coalesce(func.sum(amount_col), 0)).where(
            Transaction.workspace_id == workspace_id
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return result.scalar() or Decimal("0")

    async def sum_reporting_amount_by_classification_status(
        self,
        workspace_id: str,
        classification_status: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        absolute: bool = False,
    ) -> Decimal:
        amount_col = (
            func.abs(Transaction.reporting_amount) if absolute else Transaction.reporting_amount
        )
        stmt = select(func.coalesce(func.sum(amount_col), 0)).where(
            Transaction.workspace_id == workspace_id,
            Transaction.classification_status == classification_status,
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return result.scalar() or Decimal("0")

    async def sum_reporting_amount_for_suppliers(
        self,
        workspace_id: str,
        supplier_ids: set[str],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Decimal:
        """Signed/net spend total, restricted to the given suppliers."""
        if not supplier_ids:
            return Decimal("0")
        stmt = select(func.coalesce(func.sum(Transaction.reporting_amount), 0)).where(
            Transaction.workspace_id == workspace_id,
            Transaction.normalized_supplier_id.in_(supplier_ids),
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return result.scalar() or Decimal("0")

    async def count_by_classification_status(
        self, workspace_id: str, classification_status: str
    ) -> int:
        stmt = select(func.count(Transaction.id)).where(  # pylint: disable=not-callable
            Transaction.workspace_id == workspace_id,
            Transaction.classification_status == classification_status,
        )
        stmt = self._canonical_only(stmt)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def sum_reporting_amount_by_category_addressability(
        self,
        workspace_id: str,
        addressability_status: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Decimal:
        stmt = (
            select(func.coalesce(func.sum(Transaction.reporting_amount), 0))
            .join(Category, Transaction.category_id == Category.id)
            .where(
                Transaction.workspace_id == workspace_id,
                Category.addressability_status == addressability_status,
            )
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return result.scalar() or Decimal("0")

    async def monthly_totals(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[tuple[int, int, Decimal]]:
        """
        Returns (year, month, total_reporting_amount) rows, one per
        calendar month that has at least one transaction.
        """
        year_col = extract("year", Transaction.posting_date)
        month_col = extract("month", Transaction.posting_date)
        stmt = (
            select(
                year_col.label("year"),
                month_col.label("month"),
                func.sum(Transaction.reporting_amount).label("amount"),
            )
            .where(Transaction.workspace_id == workspace_id)
            .group_by(year_col, month_col)
            .order_by(year_col, month_col)
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return [
            (int(row.year), int(row.month), row.amount or Decimal("0"))
            for row in result.all()
        ]

    async def sum_by_category(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[tuple[str, str, Decimal]]:
        """Returns (category_id, category_name, total_reporting_amount) rows."""
        stmt = (
            select(
                Category.id,
                Category.name,
                func.coalesce(func.sum(Transaction.reporting_amount), 0).label("amount"),
            )
            .join(Category, Transaction.category_id == Category.id)
            .where(Transaction.workspace_id == workspace_id)
            .group_by(Category.id, Category.name)
            .order_by(func.sum(Transaction.reporting_amount).desc())
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return [(row.id, row.name, row.amount) for row in result.all()]

    async def sum_by_supplier(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[tuple[str, Decimal]]:
        """Returns (supplier_id, total_reporting_amount) rows for classified suppliers."""
        stmt = (
            select(
                Transaction.normalized_supplier_id,
                func.coalesce(func.sum(Transaction.reporting_amount), 0).label("amount"),
            )
            .where(
                Transaction.workspace_id == workspace_id,
                Transaction.normalized_supplier_id.isnot(None),
            )
            .group_by(Transaction.normalized_supplier_id)
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return [(row.normalized_supplier_id, row.amount) for row in result.all()]

    async def sum_by_supplier_with_name(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[tuple[str, str, Decimal]]:
        """Returns (supplier_id, supplier_name, total_reporting_amount) rows, richest first."""
        stmt = (
            select(
                Transaction.normalized_supplier_id,
                Supplier.display_name,
                func.coalesce(func.sum(Transaction.reporting_amount), 0).label("amount"),
            )
            .join(Supplier, Transaction.normalized_supplier_id == Supplier.id)
            .where(Transaction.workspace_id == workspace_id)
            .group_by(Transaction.normalized_supplier_id, Supplier.display_name)
            .order_by(func.sum(Transaction.reporting_amount).desc())
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return [
            (row.normalized_supplier_id, row.display_name, row.amount)
            for row in result.all()
        ]

    async def sum_by_addressability_bucket(
        self,
        workspace_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict[str, Decimal]:
        """
        Returns {bucket: total_reporting_amount} where bucket is one of
        "ADDRESSABLE", "NOT_ADDRESSABLE", or "UNMAPPED". A transaction with
        no category, or a category not yet marked addressable/not-addressable
        (e.g. still "UNREVIEWED"), falls into "UNMAPPED".
        """
        bucket_expr = case(
            (Category.addressability_status == "ADDRESSABLE", "ADDRESSABLE"),
            (Category.addressability_status == "NOT_ADDRESSABLE", "NOT_ADDRESSABLE"),
            else_="UNMAPPED",
        )
        stmt = (
            select(
                bucket_expr.label("bucket"),
                func.coalesce(func.sum(Transaction.reporting_amount), 0).label("amount"),
            )
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(Transaction.workspace_id == workspace_id)
            .group_by(bucket_expr)
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return {row.bucket: row.amount for row in result.all()}

    async def sum_by_category_for_suppliers(
        self,
        workspace_id: str,
        supplier_ids: set[str],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[tuple[str, str, Decimal]]:
        """Returns (category_id, category_name, total_reporting_amount) rows, restricted to the given suppliers."""
        stmt = (
            select(
                Category.id,
                Category.name,
                func.coalesce(func.sum(Transaction.reporting_amount), 0).label("amount"),
            )
            .join(Category, Transaction.category_id == Category.id)
            .where(
                Transaction.workspace_id == workspace_id,
                Transaction.normalized_supplier_id.in_(supplier_ids),
            )
            .group_by(Category.id, Category.name)
            .order_by(func.sum(Transaction.reporting_amount).desc())
        )
        stmt = self._canonical_only(stmt)
        stmt = self._apply_date_range(stmt, start_date, end_date)
        result = await self.session.execute(stmt)
        return [(row.id, row.name, row.amount) for row in result.all()]
