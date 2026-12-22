"""Bring the database schema up to date at startup.

A database is in one of three states:
- new: no tables. Create them at the current schema and mark it as up to date.
- legacy: tables made by `create_all` and no `alembic_version` table (the first production
  database). Its schema equals the last revision before migrations were in use, so mark that
  revision and then upgrade.
- versioned: run the pending migrations.
"""
import asyncio
import logging
import os

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

import playlist_generator.models  # noqa: F401 - registers all models with Base
from playlist_generator.database import Base

logger = logging.getLogger(__name__)

LEGACY_BASELINE_REVISION = "298ada6f810a"
ALEMBIC_DIRECTORY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alembic")


def build_alembic_config(database_url: str) -> Config:
    # No config file: alembic would otherwise reconfigure the application's logging.
    config = Config()
    config.set_main_option("script_location", ALEMBIC_DIRECTORY)
    config.set_main_option("sqlalchemy.url", database_url)
    return config


async def read_table_names(database_url: str) -> list[str]:
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(lambda sync_connection: inspect(sync_connection).get_table_names())
    finally:
        await engine.dispose()


async def create_current_schema(database_url: str) -> None:
    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


async def migrate_database(database_url: str) -> None:
    config = build_alembic_config(database_url)
    tables = await read_table_names(database_url)

    # alembic's env.py starts its own event loop, so it runs in a worker thread.
    if not tables:
        logger.info("New database: creating tables.")
        await create_current_schema(database_url)
        await asyncio.to_thread(command.stamp, config, "head")
        return
    if "alembic_version" not in tables:
        logger.info("Existing database without a version: marking revision %s.", LEGACY_BASELINE_REVISION)
        await asyncio.to_thread(command.stamp, config, LEGACY_BASELINE_REVISION)
    await asyncio.to_thread(command.upgrade, config, "head")
