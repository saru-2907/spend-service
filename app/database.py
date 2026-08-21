from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import settings

# SQLAlchemy with asyncpg requires postgresql+asyncpg:// scheme
database_url = settings.DATABASE_URL
if database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)

# Strip any Prisma specific schema query params
if "?schema=" in database_url:
    database_url = database_url.split("?schema=")[0]

engine = create_async_engine(database_url, echo=False)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

async def get_db():
    """
    FastAPI dependency that yields a database session.
    """
    async with AsyncSessionLocal() as session:
        yield session
