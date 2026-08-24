from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ClassificationRule
from app.repositories.base_repository import BaseRepository


class ClassificationRuleRepository(BaseRepository[ClassificationRule]):
    def __init__(self, session: AsyncSession):
        super().__init__(ClassificationRule, session)

    async def find_filtered(
        self,
        status: Optional[str] = None,
        target_category_id: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[ClassificationRule]:
        """
        Returns rules ordered by precedence rank: lowest priority value wins,
        so the rules engine evaluates them in the order returned here.
        """
        stmt = select(ClassificationRule)
        if status:
            stmt = stmt.where(ClassificationRule.status == status)
        if target_category_id:
            stmt = stmt.where(
                ClassificationRule.target_category_id == target_category_id
            )
        stmt = (
            stmt.order_by(
                ClassificationRule.priority.asc(), ClassificationRule.name.asc()
            )
            .offset(skip)
            .limit(take)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
