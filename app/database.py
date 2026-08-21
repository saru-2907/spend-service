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


async def init_db():
    """
    Utility to automatically create the database and tables on startup.
    """
    import asyncpg
    from urllib.parse import urlparse
    from app.models import Base

    # 1. Parse database name
    parsed = urlparse(database_url)
    db_name = parsed.path.lstrip("/")

    # 2. Check and create database
    netloc = parsed.netloc
    default_db_url = f"postgresql://{netloc}/postgres"

    try:
        conn = await asyncpg.connect(default_db_url)
        try:
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1", db_name
            )
            if not exists:
                print(f"Database '{db_name}' does not exist. Creating...")
                await conn.execute(f"CREATE DATABASE {db_name}")
                print(f"Database '{db_name}' created successfully.")
            else:
                print(f"Database '{db_name}' already exists.")
        finally:
            await conn.close()
    except Exception as e:
        print(f"Warning: Could not check/create database '{db_name}' from default DB: {e}")

    # 3. Create all tables
    async with engine.begin() as conn:
        print("Creating all tables if they do not exist...")
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables initialized successfully.")

