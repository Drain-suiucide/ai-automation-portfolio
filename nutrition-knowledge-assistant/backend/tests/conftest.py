from __future__ import annotations

import os

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "postgres: requires a disposable PostgreSQL database")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    del config
    if os.environ.get("NUTRITION_TEST_DATABASE_URL"):
        return
    postgres_items = [item for item in items if "postgres" in item.keywords]
    if postgres_items:
        pytest.exit(
            "NUTRITION_TEST_DATABASE_URL is required for PostgreSQL integration tests", returncode=2
        )
