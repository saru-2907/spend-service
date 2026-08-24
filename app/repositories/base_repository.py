from typing import Generic, Optional, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """
    Base repository providing generic CRUD operations for SQLAlchemy models.
    """

    def __init__(self, model: type[T], session: AsyncSession):
        self.model = model
        self.session = session

    async def create(self, data: dict) -> T:
        instance = self.model(**data)
        self.session.add(instance)
        await self.session.commit()
        await self.session.refresh(instance)
        return instance

    async def find_by_id(self, id: str) -> Optional[T]:
        return await self.session.get(self.model, id)

    async def find_all(
        self, skip: Optional[int] = None, take: Optional[int] = None
    ) -> list[T]:
        stmt = select(self.model)
        if skip is not None:
            stmt = stmt.offset(skip)
        if take is not None:
            stmt = stmt.limit(take)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count(self) -> int:
        stmt = select(func.count()).select_from(self.model)  # pylint: disable=not-callable
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def update(self, id: str, data: dict) -> T:
        instance = await self.find_by_id(id)
        if not instance:
            raise ValueError(f"Record with id {id} not found")
        for key, value in data.items():
            setattr(instance, key, value)
        await self.session.commit()
        await self.session.refresh(instance)
        return instance

    async def delete(self, id: str) -> T:
        instance = await self.find_by_id(id)
        if not instance:
            raise ValueError(f"Record with id {id} not found")
        await self.session.delete(instance)
        await self.session.commit()
        return instance

    async def upsert(self, id: str, data: dict) -> T:
        """
        Generic upsert method. Performs a lookup by ID first.
        If the record exists, it updates it. If not, it creates a new one.
        """
        instance = await self.find_by_id(id)
        if instance:
            for key, value in data.items():
                setattr(instance, key, value)
        else:
            instance = self.model(**data)
            self.session.add(instance)
        await self.session.commit()
        await self.session.refresh(instance)
        return instance
