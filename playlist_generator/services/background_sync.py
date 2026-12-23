"""Sync every user's play history on a timer, so no plays fall out of Spotify's last-50 window."""
import asyncio
import logging
from collections.abc import Awaitable, Callable

import spotipy
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from playlist_generator.models.user import User
from playlist_generator.services import skips as skips_service

logger = logging.getLogger(__name__)

ClientFactory = Callable[[User, AsyncSession], Awaitable[spotipy.Spotify]]


async def sync_one_user(user: User, db: AsyncSession, client_factory: ClientFactory) -> int:
    spotify = await client_factory(user, db)
    return await skips_service.sync_play_history(user.id, spotify, db, pages=1)


async def sync_all_users(
    session_factory: async_sessionmaker[AsyncSession], client_factory: ClientFactory
) -> dict[str, int]:
    """Sync each user in its own session. One failing user never stops the others."""
    added: dict[str, int] = {}
    async with session_factory() as db:
        users = list((await db.execute(select(User))).scalars().all())
    for user in users:
        try:
            async with session_factory() as db:
                added[user.id] = await sync_one_user(user, db, client_factory)
        except Exception as error:
            logger.warning("Background sync failed for user %s: %s", user.spotify_user_id, error)
    return added


async def run_sync_loop(
    interval_seconds: float,
    session_factory: async_sessionmaker[AsyncSession],
    client_factory: ClientFactory,
) -> None:
    while True:
        added = await sync_all_users(session_factory, client_factory)
        logger.info("Background sync done: %d new plays for %d users", sum(added.values()), len(added))
        await asyncio.sleep(interval_seconds)
