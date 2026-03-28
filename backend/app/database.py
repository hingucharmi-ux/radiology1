"""SQLAlchemy async engine and session management."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings, try_load_database_url_from_secret_manager

# Resolve DATABASE_URL: prefer env, fallback to Secret Manager on GCP
settings = get_settings()
database_url = settings.DATABASE_URL

# On GCP, try Secret Manager when using localhost/default URL (e.g. not injected by Cloud Run)
if settings.GCP_PROJECT_ID and "localhost" in database_url:
    secret_url = try_load_database_url_from_secret_manager()
    if secret_url:
        database_url = secret_url

engine = create_async_engine(
    database_url,
    echo=False,  # Set True for SQL logging during development
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that yields a database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
