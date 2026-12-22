"""Startup migration against real SQLite files, covering the three states a database can be in."""
import sqlite3

import pytest

from playlist_generator.migrations import migrate_database


async def create_legacy_database(path: str) -> None:
    """What production looked like: tables made by create_all, no alembic_version, no liked_songs_count."""
    from sqlalchemy.ext.asyncio import create_async_engine

    import playlist_generator.models  # noqa: F401
    from playlist_generator.database import Base

    engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    connection = sqlite3.connect(path)
    connection.execute("ALTER TABLE users DROP COLUMN liked_songs_count")
    connection.execute(
        "INSERT INTO users (id, spotify_user_id, access_token, refresh_token, token_expires_at, created_at, updated_at)"
        " VALUES ('u1', 'sp1', 'a', 'r', 0, 0, 0)"
    )
    connection.commit()
    connection.close()


def read_state(path: str) -> tuple[list[str], list[tuple]]:
    connection = sqlite3.connect(path)
    columns = [row[1] for row in connection.execute("PRAGMA table_info(users)")]
    try:
        versions = list(connection.execute("SELECT version_num FROM alembic_version"))
    except sqlite3.OperationalError:
        versions = []
    connection.close()
    return columns, versions


@pytest.mark.asyncio
async def test_legacy_database_gets_new_column_and_keeps_data(tmp_path):
    path = str(tmp_path / "legacy.db")
    await create_legacy_database(path)

    await migrate_database(f"sqlite+aiosqlite:///{path}")

    columns, versions = read_state(path)
    assert "liked_songs_count" in columns
    assert versions == [("a41c9d7e2b10",)]
    connection = sqlite3.connect(path)
    assert connection.execute("SELECT id, liked_songs_count FROM users").fetchall() == [("u1", 30)]
    connection.close()


@pytest.mark.asyncio
async def test_new_database_is_created_at_head(tmp_path):
    path = str(tmp_path / "new.db")

    await migrate_database(f"sqlite+aiosqlite:///{path}")

    columns, versions = read_state(path)
    assert "liked_songs_count" in columns
    assert versions == [("a41c9d7e2b10",)]


@pytest.mark.asyncio
async def test_running_twice_changes_nothing(tmp_path):
    path = str(tmp_path / "twice.db")
    await create_legacy_database(path)
    url = f"sqlite+aiosqlite:///{path}"

    await migrate_database(url)
    await migrate_database(url)

    columns, versions = read_state(path)
    assert columns.count("liked_songs_count") == 1
    assert versions == [("a41c9d7e2b10",)]
