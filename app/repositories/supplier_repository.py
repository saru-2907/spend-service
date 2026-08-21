from sqlalchemy.ext.asyncio import AsyncSession
from app.models.spend import Supplier
from app.repositories.base_repository import BaseRepository

class SupplierRepository(BaseRepository[Supplier]):
    def __init__(self, session: AsyncSession):
        super().__init__(Supplier, session)
