from typing import Optional, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ClassificationDecision, ClassificationRule
from app.repositories.base_repository import BaseRepository


class ClassificationDecisionRepository(BaseRepository[ClassificationDecision]):

    def __init__(self, session: AsyncSession):
        super().__init__(ClassificationDecision, session)

    async def count_referencing_category(
        self, workspace_id: str, category_id: str
    ) -> int:
        stmt = select(
            func.count(func.distinct(ClassificationDecision.id))  # pylint: disable=not-callable
        ).where(
            ClassificationDecision.workspace_id == workspace_id,
            (ClassificationDecision.suggested_category_id == category_id)
            | (ClassificationDecision.final_category_id == category_id),
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def find_all_by_workspace(self, workspace_id: str) -> List[ClassificationDecision]:
        stmt = select(ClassificationDecision).where(
            ClassificationDecision.workspace_id == workspace_id
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_latest_by_transaction(
        self, workspace_id: str, transaction_id: str
    ) -> Optional[ClassificationDecision]:
        stmt = (
            select(ClassificationDecision)
            .where(
                ClassificationDecision.workspace_id == workspace_id,
                ClassificationDecision.transaction_id == transaction_id,
            )
            .order_by(ClassificationDecision.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_history_by_transaction(
        self, workspace_id: str, transaction_id: str
    ) -> List[ClassificationDecision]:
        stmt = (
            select(ClassificationDecision)
            .where(
                ClassificationDecision.workspace_id == workspace_id,
                ClassificationDecision.transaction_id == transaction_id,
            )
            .order_by(ClassificationDecision.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class ClassificationRuleRepository(BaseRepository[ClassificationRule]):
    def __init__(self, session: AsyncSession):
        super().__init__(ClassificationRule, session)

    async def find_active_by_target_category(
        self, workspace_id: str, category_id: str
    ) -> list[ClassificationRule]:
        stmt = select(ClassificationRule).where(
            ClassificationRule.workspace_id == workspace_id,
            ClassificationRule.target_category_id == category_id,
            ClassificationRule.status == "ACTIVE",
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_active_by_category(self, workspace_id: str) -> dict[str, int]:
        """One grouped query for every category's active-rule count."""
        stmt = (
            select(
                ClassificationRule.target_category_id,
                func.count(ClassificationRule.id),  # pylint: disable=not-callable
            )
            .where(
                ClassificationRule.workspace_id == workspace_id,
                ClassificationRule.status == "ACTIVE",
            )
            .group_by(ClassificationRule.target_category_id)
        )
        result = await self.session.execute(stmt)
        return {str(cat_id): count for cat_id, count in result.all()}

    async def count_active_total(self, workspace_id: str) -> int:
        stmt = select(func.count(ClassificationRule.id)).where(  # pylint: disable=not-callable
            ClassificationRule.workspace_id == workspace_id,
            ClassificationRule.status == "ACTIVE",
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0