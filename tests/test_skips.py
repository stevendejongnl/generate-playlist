"""Track names on the Skips page: a name is shown for every played track."""
import time

import pytest

from playlist_generator.models.track_cache import PlayHistory, TrackCache
from playlist_generator.services import skips
from tests.fake_spotify import FakeSpotify, api_track

THIRTY_ONE_DAYS = 31 * 24 * 60 * 60


async def add_play(db, user, track_id, played_at="2026-05-10T10:18:00Z"):
    db.add(PlayHistory(
        user_id=user.id, spotify_track_id=track_id, played_at=played_at,
        actual_play_ms=1000, play_percentage=0.0, was_skipped=1,
    ))
    await db.commit()


@pytest.mark.asyncio
async def test_expired_cache_row_still_gives_the_name(db_session, sample_user):
    db_session.add(TrackCache(
        spotify_track_id="old", track_name="Old Song", artist_name="Old Artist",
        duration_ms=200_000, fetched_at=time.time() - THIRTY_ONE_DAYS,
    ))
    await add_play(db_session, sample_user, "old")

    summary = await skips.get_skip_summary(sample_user.id, db_session)
    history = await skips.get_play_history(sample_user.id, db_session)

    assert summary["old"]["name"] == "Old Song"
    assert history[0].name == "Old Song"
    assert history[0].artist == "Old Artist"


@pytest.mark.asyncio
async def test_sync_fills_names_for_plays_without_a_cache_row(db_session, sample_user):
    await add_play(db_session, sample_user, "lost")
    spotify = FakeSpotify(known_tracks=[api_track("lost", name="Found Song", artist="Found Artist")])

    await skips.sync_play_history(sample_user.id, spotify, db_session)

    summary = await skips.get_skip_summary(sample_user.id, db_session)
    assert summary["lost"]["name"] == "Found Song"
    assert summary["lost"]["artist"] == "Found Artist"


@pytest.mark.asyncio
async def test_names_are_fetched_in_batches_of_fifty(db_session, sample_user):
    for number in range(120):
        await add_play(db_session, sample_user, f"t{number}", played_at=f"2026-05-10T10:{number % 60:02d}:{number // 60:02d}Z")
    spotify = FakeSpotify(known_tracks=[api_track(f"t{number}") for number in range(120)])

    await skips.sync_play_history(sample_user.id, spotify, db_session)

    assert [len(batch) for batch in spotify.tracks_requests] == [50, 50, 20]


@pytest.mark.asyncio
async def test_named_tracks_are_not_fetched_again(db_session, sample_user):
    db_session.add(TrackCache(spotify_track_id="known", track_name="Known", artist_name="A", duration_ms=1))
    await add_play(db_session, sample_user, "known")
    spotify = FakeSpotify()

    await skips.sync_play_history(sample_user.id, spotify, db_session)

    assert spotify.tracks_requests == []
