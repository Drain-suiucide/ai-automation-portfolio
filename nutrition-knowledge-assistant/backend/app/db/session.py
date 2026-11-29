from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def create_database_engine(url: str | None = None) -> Engine:
    """Create a PostgreSQL engine; never substitutes a fake/local database."""
    database_url = url or get_settings().database_url.get_secret_value()
    return create_engine(database_url, pool_pre_ping=True, future=True)


SessionFactory = sessionmaker(class_=Session, expire_on_commit=False)


def configure_session_factory(engine: Engine) -> None:
    SessionFactory.configure(bind=engine)
