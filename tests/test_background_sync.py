import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from playlist_generator.models import User
from playlist_generator.models.track_cache import PlayHistory
from playlist_generator.services.background_sync import sync_all_users
from tests.fake_spotify import FakeSpotify, api_track


def play(track_id: str, played_at: str) -> dict:
    return {"track": api_track(track_id), "played_at": played_at}


async def add_user(db, spotify_user_id: str) -> User:
    user = User(
        spotify_user_id=spotify_user_id, display_name=spotify_user_id,
        access_token="x", refresh_token="x", token_expires_at=9999999999.0, token_scopes="x",
    )
    db.add(user)
    await db.commit()
    return user


@pytest.mark.asyncio
async def test_sync_all_users_stores_plays_for_each_user(db_session, sample_user):
    other = await add_user(db_session, "other")
    spotify = FakeSpotify(recently_played=[play("t1", "2026-12-23T10:00:00Z")])

    async def client_factory(user, db):
        return spotify

    added = await sync_all_users(async_sessionmaker(bind=db_session.bind), client_factory)

    assert added == {sample_user.id: 1, other.id: 1}
    rows = (await db_session.execute(select(PlayHistory))).scalars().all()
    assert {row.user_id for row in rows} == {sample_user.id, other.id}


@pytest.mark.asyncio
async def test_one_failing_user_does_not_stop_the_others(db_session, sample_user):
    broken = await add_user(db_session, "broken")
    spotify = FakeSpotify(recently_played=[play("t1", "2026-12-23T10:00:00Z")])

    async def client_factory(user, db):
        if user.id == broken.id:
            raise RuntimeError("token revoked")
        return spotify

    added = await sync_all_users(async_sessionmaker(bind=db_session.bind), client_factory)

    assert added == {sample_user.id: 1}
