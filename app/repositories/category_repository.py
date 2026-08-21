from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import Category
from app.repositories.base_repository import BaseRepository

class CategoryRepository(BaseRepository[Category]):
    def __init__(self, session: AsyncSession):
        super().__init__(Category, session)
