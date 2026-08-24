import asyncio

from sqlalchemy import text

from app.database import AsyncSessionLocal
from app.models import Base


async def main():
    # Derived from the ORM metadata so newly added models are always included
    # and the list cannot drift out of sync with app/models/.
    tables = sorted(Base.metadata.tables.keys())

    async with AsyncSessionLocal() as session:
        print(f"Database record counts ({len(tables)} tables):")
        for t in tables:
            res = await session.execute(text(f"SELECT count(*) FROM {t}"))
            print(f" - {t}: {res.scalar()}")


if __name__ == "__main__":
    asyncio.run(main())
