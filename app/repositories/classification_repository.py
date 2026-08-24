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
