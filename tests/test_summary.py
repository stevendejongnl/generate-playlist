import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.base_list import BasePlaylist, BaseTrack
from playlist_generator.models.blacklist import BlacklistPlaylist, BlacklistTrack
from playlist_generator.models.target import TargetPlaylist
from playlist_generator.models.user import User
from playlist_generator.services import base_list as base_list_service
from playlist_generator.services.summary import summarize


@pytest.mark.asyncio
async def test_summary_of_new_user_is_not_ready_to_generate(db_session: AsyncSession, sample_user: User):
    sample_user.liked_songs_count = 0
    summary = await summarize(sample_user, db_session)

    assert summary.source_playlists == 0
    assert summary.source_tracks == 0
    assert summary.has_sources is False
    assert summary.default_target is None
    assert summary.ready is False


@pytest.mark.asyncio
async def test_summary_counts_everything(db_session: AsyncSession, sample_user: User):
    db_session.add_all([
        BasePlaylist(user_id=sample_user.id, spotify_playlist_id="p1", playlist_name="One"),
        BasePlaylist(user_id=sample_user.id, spotify_playlist_id="p2", playlist_name="Two"),
        BaseTrack(user_id=sample_user.id, spotify_track_id="t1"),
        BlacklistTrack(user_id=sample_user.id, spotify_track_id="b1"),
        BlacklistTrack(user_id=sample_user.id, spotify_track_id="b2"),
        BlacklistPlaylist(user_id=sample_user.id, spotify_playlist_id="bp1"),
        TargetPlaylist(user_id=sample_user.id, spotify_playlist_id="tp1", playlist_name="Mix", is_default=1),
    ])
    await db_session.commit()

    summary = await summarize(sample_user, db_session)

    assert summary.source_playlists == 2
    assert summary.source_tracks == 1
    assert summary.liked_songs == 30
    assert summary.blocked_tracks == 2
    assert summary.blocked_playlists == 1
    assert summary.default_target.playlist_name == "Mix"
    assert summary.ready is True


@pytest.mark.asyncio
async def test_summary_only_counts_own_rows(db_session: AsyncSession, sample_user: User):
    other = User(
        spotify_user_id="other", access_token="x", refresh_token="y", token_expires_at=0.0
    )
    db_session.add(other)
    await db_session.commit()
    db_session.add(BaseTrack(user_id=other.id, spotify_track_id="theirs"))
    await db_session.commit()

    summary = await summarize(sample_user, db_session)

    assert summary.source_tracks == 0


@pytest.mark.asyncio
async def test_summary_default_target_falls_back_to_first(db_session: AsyncSession, sample_user: User):
    db_session.add(TargetPlaylist(user_id=sample_user.id, spotify_playlist_id="tp1", playlist_name="A", is_default=0))
    await db_session.commit()

    summary = await summarize(sample_user, db_session)

    assert summary.default_target.playlist_name == "A"


@pytest.mark.asyncio
async def test_set_liked_songs_count_clamps(db_session: AsyncSession, sample_user: User):
    assert await base_list_service.set_liked_songs_count(sample_user, 50, db_session) == 50
    assert await base_list_service.set_liked_songs_count(sample_user, -5, db_session) == 0
    assert await base_list_service.set_liked_songs_count(sample_user, 9999, db_session) == 200
    assert sample_user.liked_songs_count == 200
