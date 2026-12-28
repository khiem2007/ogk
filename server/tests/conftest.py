from collections.abc import Iterator
import base64
import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from server.app.db.session import create_app_engine


os.environ.setdefault(
    "OGK_DATA_ENCRYPTION_KEYS",
    json.dumps({"test-key": base64.b64encode(bytes(range(32))).decode("ascii")}),
)
os.environ.setdefault("OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID", "test-key")
os.environ.setdefault(
    "OGK_LOOKUP_HMAC_KEY",
    base64.b64encode(bytes(range(32, 64))).decode("ascii"),
)
os.environ.setdefault("OGK_LOOKUP_HMAC_KEY_ID", "test-lookup")


@pytest.fixture
def migrated_sqlite(tmp_path: Path) -> Iterator[tuple[Engine, sessionmaker[Session]]]:
    database_path = tmp_path / "ogk-test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    alembic_config = Config("server/alembic.ini")
    alembic_config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(alembic_config, "head")

    test_engine = create_app_engine(database_url)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    try:
        yield test_engine, TestSession
    finally:
        test_engine.dispose()
