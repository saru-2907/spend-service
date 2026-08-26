from typing import List, Optional
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import DecisionItem
from app.repositories.base_repository import BaseRepository


class DecisionItemRepository(BaseRepository[DecisionItem]):
    def __init__(self, session: AsyncSession):
        super().__init__(DecisionItem, session)

    async def find_one_in_workspace(
        self, workspace_id: str, item_id: str
    ) -> Optional[DecisionItem]:
        stmt = select(DecisionItem).where(
            DecisionItem.id == item_id,
            DecisionItem.workspace_id == workspace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_queue(
        self,
        workspace_id: str,
        type: Optional[str] = None,
        status: Optional[str] = None,
        assigned_to: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[DecisionItem]:
        stmt = select(DecisionItem).where(DecisionItem.workspace_id == workspace_id)
        if type:
            stmt = stmt.where(DecisionItem.type == type)
        if status:
            stmt = stmt.where(DecisionItem.status == status)
        if assigned_to:
            stmt = stmt.where(DecisionItem.assigned_to == assigned_to)
        stmt = stmt.order_by(
            DecisionItem.priority.asc().nulls_last(), DecisionItem.created_at.asc()
        ).offset(skip).limit(take)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_type(
        self, workspace_id: str, types: list[str], status: str = "OPEN"
    ) -> dict[str, int]:
        """
        Scoped to a specific set of types — this developer owns
        CLASSIFICATION_REVIEW, NEW_SUPPLIER, SUPPLIER_MATCH only.
        SPEND_SIGNAL counts come from a separate SpendSignal table owned
        by a different module and are not included here.
        """
        stmt = (
            select(DecisionItem.type, func.count(DecisionItem.id))  # pylint: disable=not-callable
            .where(
                DecisionItem.workspace_id == workspace_id,
                DecisionItem.status == status,
                DecisionItem.type.in_(types),
            )
            .group_by(DecisionItem.type)
        )
        result = await self.session.execute(stmt)
        return {t: count for t, count in result.all()}

    
    async def find_open_new_supplier_items(self, workspace_id: str) -> List[DecisionItem]:
        stmt = (
            select(DecisionItem)
            .where(
                DecisionItem.workspace_id == workspace_id,
                DecisionItem.type == "NEW_SUPPLIER",
                DecisionItem.status.in_(["OPEN", "IN_REVIEW"]),
            )
            .order_by(DecisionItem.priority.asc().nulls_last(), DecisionItem.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_recently_resolved(
        self, workspace_id: str, type: str, limit: int = 25
    ) -> List[DecisionItem]:
        stmt = (
            select(DecisionItem)
            .where(
                DecisionItem.workspace_id == workspace_id,
                DecisionItem.type == type,
                DecisionItem.status.in_(["RESOLVED", "REVERSED"]),
            )
            .order_by(DecisionItem.resolved_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_open_classification_reviews(self, workspace_id: str) -> List[DecisionItem]:
        stmt = (
            select(DecisionItem)
            .where(
                DecisionItem.workspace_id == workspace_id,
                DecisionItem.type == "CLASSIFICATION_REVIEW",
                DecisionItem.status.in_(["OPEN", "IN_REVIEW"]),
            )
            .order_by(DecisionItem.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_open_supplier_match_items(self, workspace_id: str) -> List[DecisionItem]:
        stmt = (
            select(DecisionItem)
            .where(
                DecisionItem.workspace_id == workspace_id,
                DecisionItem.type == "SUPPLIER_MATCH",
                DecisionItem.status.in_(["OPEN", "IN_REVIEW"]),
            )
            .order_by(DecisionItem.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_open_by_source(
        self, workspace_id: str, source_object_type: str, source_object_id: str
    ) -> List[DecisionItem]:
        stmt = select(DecisionItem).where(
            DecisionItem.workspace_id == workspace_id,
            DecisionItem.source_object_type == source_object_type,
            DecisionItem.source_object_id == source_object_id,
            DecisionItem.status.in_(["OPEN", "IN_REVIEW"]),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())