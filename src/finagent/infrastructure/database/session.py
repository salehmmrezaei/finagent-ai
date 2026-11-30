
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from finagent.core.config import get_settings


settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,        # helps detect stale pooled connections before they are reused.
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)
