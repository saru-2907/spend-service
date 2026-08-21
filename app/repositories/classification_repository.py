from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import ClassificationDecision
from app.repositories.base_repository import BaseRepository

class ClassificationDecisionRepository(BaseRepository[ClassificationDecision]):
    def __init__(self, session: AsyncSession):
        super().__init__(ClassificationDecision, session)
