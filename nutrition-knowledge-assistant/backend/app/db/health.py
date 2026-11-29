from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine


def check_database_health(engine: Engine) -> bool:
    """Return true only when the configured PostgreSQL connection responds."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
