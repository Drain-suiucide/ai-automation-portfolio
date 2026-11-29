FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir \
    alembic fastapi pgvector 'psycopg[binary]' pydantic-settings sqlalchemy
COPY app ./app
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic

CMD ["alembic", "upgrade", "head"]
