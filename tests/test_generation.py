import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.base_list import BaseTrack, BasePlaylist
from playlist_generator.models.blacklist import BlacklistTrack, BlacklistPlaylist
from playlist_generator.models.history import GenerationHistory, GenerationHistoryTrack
from playlist_generator.models.user import User
from playlist_generator.services import generation as gen
from playlist_generator.services.generation import GenerationResult, TrackInfo, _apply_limits
from tests.fake_spotify import FakeSpotify, api_track


# ── Unit tests for _apply_limits ─────────────────────

def test_apply_limits_no_limits():
    tracks = [TrackInfo(f"t{i}", f"Track {i}", "Artist", 180_000) for i in range(10)]
    result = _apply_limits(tracks, None, None)
    assert len(result) == 10


def test_apply_limits_max_tracks():
    tracks = [TrackInfo(f"t{i}", f"Track {i}", "Artist", 180_000) for i in range(10)]
    result = _apply_limits(tracks, 5, None)
    assert len(result) == 5


def test_apply_limits_max_minutes():
    tracks = [TrackInfo(f"t{i}", f"Track {i}", "Artist", 180_000) for i in range(10)]
    # 3 minutes each, max 10 minutes = 3 tracks (9 min), 4th would exceed
    result = _apply_limits(tracks, None, 10)
    assert len(result) == 3


def test_apply_limits_both_limits_tracks_first():
    tracks = [TrackInfo(f"t{i}", f"Track {i}", "Artist", 60_000) for i in range(100)]
    # max 5 tracks (5 min) or 60 min — tracks limit hit first
    result = _apply_limits(tracks, 5, 60)
    assert len(result) == 5


def test_apply_limits_both_limits_minutes_first():
    tracks = [TrackInfo(f"t{i}", f"Track {i}", "Artist", 300_000) for i in range(100)]
    # 5 min each, max 100 tracks or 12 min — minutes limit hit first (2 tracks = 10 min)
    result = _apply_limits(tracks, 100, 12)
    assert len(result) == 2


def test_apply_limits_empty():
    result = _apply_limits([], 10, 60)
    assert result == []


# ── Integration tests for the generation pipeline ────
#
# These use FakeSpotify (dependency injection), not mocks or patches.


async def add_base_tracks(db: AsyncSession, user: User, count: int, duration_ms: int = 200_000) -> None:
    for i in range(count):
        db.add(BaseTrack(
            user_id=user.id,
            spotify_track_id=f"track_{i}",
            track_name=f"Track {i}",
            artist_name="Artist",
            duration_ms=duration_ms,
        ))
    await db.commit()


@pytest.mark.asyncio
async def test_preview_basic(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 5)

    result = await gen.preview(user_id=sample_user.id, spotify=FakeSpotify(), db=db_session)

    assert len(result.tracks) == 5
    assert result.discovery_count == 0
    assert result.total_duration_ms == 1_000_000
    assert result.source_count == 5
    assert result.blocked_count == 0
    assert result.limited_count == 0
    assert result.warnings == []


@pytest.mark.asyncio
async def test_preview_filters_blacklisted(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 5)
    db_session.add(BlacklistTrack(user_id=sample_user.id, spotify_track_id="track_1"))
    db_session.add(BlacklistTrack(user_id=sample_user.id, spotify_track_id="track_3"))
    await db_session.commit()

    result = await gen.preview(user_id=sample_user.id, spotify=FakeSpotify(), db=db_session)

    track_ids = {t.spotify_id for t in result.tracks}
    assert len(result.tracks) == 3
    assert "track_1" not in track_ids
    assert "track_3" not in track_ids
    assert result.source_count == 5
    assert result.blocked_count == 2


@pytest.mark.asyncio
async def test_preview_blacklisted_playlist_blocks_its_tracks(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 3)
    db_session.add(BlacklistPlaylist(
        user_id=sample_user.id, spotify_playlist_id="bad_pl", playlist_name="Bad"
    ))
    await db_session.commit()
    spotify = FakeSpotify(playlists={"bad_pl": [api_track("track_0")]})

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert {t.spotify_id for t in result.tracks} == {"track_1", "track_2"}
    assert result.blocked_count == 1


@pytest.mark.asyncio
async def test_preview_with_max_tracks(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 10)

    result = await gen.preview(
        user_id=sample_user.id, spotify=FakeSpotify(), db=db_session, max_tracks=3
    )

    assert len(result.tracks) == 3
    assert result.limited_count == 7


async def add_playlist_source(db: AsyncSession, user: User, playlist_id: str = "pl1") -> None:
    db.add(BasePlaylist(user_id=user.id, spotify_playlist_id=playlist_id, playlist_name="Mine"))
    await db.commit()


@pytest.mark.asyncio
async def test_preview_with_discovery(db_session: AsyncSession, sample_user: User):
    await add_playlist_source(db_session, sample_user)
    spotify = FakeSpotify(
        playlists={"pl1": [api_track("own_1", artist="DJ")]},
        artist_top_tracks={"artist_DJ": [api_track(f"new_{i}", artist="DJ") for i in range(5)]},
    )

    result = await gen.preview(
        user_id=sample_user.id, spotify=spotify, db=db_session,
        discovery_mode="fixed", discovery_value=2,
    )

    assert result.discovery_count == 2
    assert len(result.tracks) == 3
    assert result.warnings == []


@pytest.mark.asyncio
async def test_discovery_skips_tracks_already_in_the_mix_and_blocked_tracks(db_session: AsyncSession, sample_user: User):
    await add_playlist_source(db_session, sample_user)
    db_session.add(BlacklistTrack(user_id=sample_user.id, spotify_track_id="blocked"))
    await db_session.commit()
    spotify = FakeSpotify(
        playlists={"pl1": [api_track("own_1", artist="DJ")]},
        artist_top_tracks={"artist_DJ": [api_track("own_1", artist="DJ"), api_track("blocked", artist="DJ"), api_track("fresh", artist="DJ")]},
    )

    result = await gen.preview(
        user_id=sample_user.id, spotify=spotify, db=db_session,
        discovery_mode="fixed", discovery_value=5,
    )

    assert sorted(t.spotify_id for t in result.tracks if t.is_discovery) == ["fresh"]


@pytest.mark.asyncio
async def test_discovery_takes_at_most_two_tracks_per_artist(db_session: AsyncSession, sample_user: User):
    await add_playlist_source(db_session, sample_user)
    spotify = FakeSpotify(
        playlists={"pl1": [api_track("own_1", artist="DJ")]},
        artist_top_tracks={"artist_DJ": [api_track(f"new_{i}", artist="DJ") for i in range(8)]},
    )

    result = await gen.preview(
        user_id=sample_user.id, spotify=spotify, db=db_session,
        discovery_mode="fixed", discovery_value=6,
    )

    assert result.discovery_count == 2
    assert len(spotify.artist_lookups) == 1


@pytest.mark.asyncio
async def test_preview_discovery_failure_is_reported_as_warning(db_session: AsyncSession, sample_user: User):
    await add_playlist_source(db_session, sample_user)
    spotify = FakeSpotify(
        playlists={"pl1": [api_track("own_1")]},
        artist_top_tracks_error=RuntimeError("403 Forbidden"),
    )

    result = await gen.preview(
        user_id=sample_user.id, spotify=spotify, db=db_session,
        discovery_mode="fixed", discovery_value=3,
    )

    assert len(result.tracks) == 1
    assert result.discovery_count == 0
    assert len(result.warnings) == 1
    assert "Discovery failed" in result.warnings[0]


@pytest.mark.asyncio
async def test_discovery_returning_nothing_is_reported(db_session: AsyncSession, sample_user: User):
    await add_playlist_source(db_session, sample_user)

    result = await gen.preview(
        user_id=sample_user.id, spotify=FakeSpotify(playlists={"pl1": [api_track("own_1")]}), db=db_session,
        discovery_mode="fixed", discovery_value=3,
    )

    assert result.discovery_count == 0
    assert "no new tracks" in result.warnings[0]


@pytest.mark.asyncio
async def test_discovery_without_any_artist_is_explained(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 3)

    result = await gen.preview(
        user_id=sample_user.id, spotify=FakeSpotify(), db=db_session,
        discovery_mode="fixed", discovery_value=3,
    )

    assert result.discovery_count == 0
    assert "needs artists" in result.warnings[0]


@pytest.mark.asyncio
async def test_preview_deduplicates(db_session: AsyncSession, sample_user: User):
    db_session.add(BaseTrack(
        user_id=sample_user.id, spotify_track_id="shared_track",
        track_name="Shared", duration_ms=180_000,
    ))
    db_session.add(BasePlaylist(
        user_id=sample_user.id, spotify_playlist_id="pl_with_shared", playlist_name="Has Shared",
    ))
    await db_session.commit()
    spotify = FakeSpotify(playlists={
        "pl_with_shared": [api_track("shared_track"), api_track("unique_track")],
    })

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert {t.spotify_id for t in result.tracks} == {"shared_track", "unique_track"}
    assert len(result.tracks) == 2


@pytest.mark.asyncio
async def test_preview_empty_base_list(db_session: AsyncSession, sample_user: User):
    result = await gen.preview(user_id=sample_user.id, spotify=FakeSpotify(), db=db_session)

    assert len(result.tracks) == 0
    assert result.total_duration_ms == 0


@pytest.mark.asyncio
async def test_preview_failed_source_playlist_is_reported(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 2)
    db_session.add(BasePlaylist(
        user_id=sample_user.id, spotify_playlist_id="broken_pl", playlist_name="Broken one",
    ))
    await db_session.commit()
    spotify = FakeSpotify(failing_playlists={"broken_pl"})

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert len(result.tracks) == 2
    assert len(result.warnings) == 1
    assert "Broken one" in result.warnings[0]


@pytest.mark.asyncio
async def test_preview_failed_blacklist_playlist_is_reported(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 2)
    db_session.add(BlacklistPlaylist(
        user_id=sample_user.id, spotify_playlist_id="broken_bl", playlist_name="Broken block",
    ))
    await db_session.commit()
    spotify = FakeSpotify(failing_playlists={"broken_bl"})

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert len(result.tracks) == 2
    assert len(result.warnings) == 1
    assert "Broken block" in result.warnings[0]


# ── liked songs as a source ───────────────────────────

@pytest.mark.asyncio
async def test_preview_includes_newest_liked_songs(db_session: AsyncSession, sample_user: User):
    sample_user.liked_songs_count = 2
    await db_session.commit()
    spotify = FakeSpotify(liked=[api_track(f"liked_{i}") for i in range(10)])

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert {t.spotify_id for t in result.tracks} == {"liked_0", "liked_1"}
    assert result.liked_count == 2
    assert spotify.liked_limits == [2]


@pytest.mark.asyncio
async def test_preview_liked_songs_off_does_not_call_spotify(db_session: AsyncSession, sample_user: User):
    sample_user.liked_songs_count = 0
    await db_session.commit()
    spotify = FakeSpotify(liked=[api_track("liked_0")])

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert result.tracks == []
    assert result.liked_count == 0
    assert spotify.liked_limits == []


@pytest.mark.asyncio
async def test_preview_liked_songs_are_deduplicated_against_sources(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 1)
    spotify = FakeSpotify(liked=[api_track("track_0"), api_track("liked_1")])

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert len(result.tracks) == 2
    assert result.liked_count == 1


@pytest.mark.asyncio
async def test_preview_liked_songs_failure_is_reported(db_session: AsyncSession, sample_user: User):
    await add_base_tracks(db_session, sample_user, 2)
    spotify = FakeSpotify(liked_error=RuntimeError("scope missing"))

    result = await gen.preview(user_id=sample_user.id, spotify=spotify, db=db_session)

    assert len(result.tracks) == 2
    assert len(result.warnings) == 1
    assert "iked" in result.warnings[0]


# ── write_tracks: writes exactly what was passed in, no re-generation ────

@pytest.mark.asyncio
async def test_write_tracks_writes_exact_track_list(db_session: AsyncSession, sample_user: User):
    tracks = [
        TrackInfo("track_a", "Song A", "Artist A", 200_000),
        TrackInfo("track_b", "Song B", "Artist B", 180_000, is_discovery=True),
    ]
    result = GenerationResult(
        tracks=tracks,
        total_duration_ms=sum(t.duration_ms for t in tracks),
        discovery_count=1,
    )
    spotify = FakeSpotify()

    written = await gen.write_tracks(
        user_id=sample_user.id,
        target_playlist_id="playlist_xyz",
        target_playlist_name="My Mix",
        spotify=spotify,
        db=db_session,
        result=result,
        max_tracks=10,
        discovery_mode="fixed",
        discovery_value=1,
    )

    assert written is result
    assert spotify.replaced == [("playlist_xyz", [])]
    assert spotify.added == [("playlist_xyz", ["spotify:track:track_a", "spotify:track:track_b"])]

    history = (await db_session.execute(select(GenerationHistory))).scalar_one()
    assert history.target_playlist_id == "playlist_xyz"
    assert history.track_count == 2
    assert history.discovery_count == 1
    assert history.max_tracks_param == 10

    history_tracks = (
        (await db_session.execute(select(GenerationHistoryTrack).order_by(GenerationHistoryTrack.position)))
        .scalars()
        .all()
    )
    assert [t.spotify_track_id for t in history_tracks] == ["track_a", "track_b"]
    assert history_tracks[1].is_discovery == 1


@pytest.mark.asyncio
async def test_write_tracks_chunks_at_100(db_session: AsyncSession, sample_user: User):
    tracks = [TrackInfo(f"t{i}", f"S{i}", "A", 1000) for i in range(250)]
    result = GenerationResult(tracks=tracks, total_duration_ms=250_000, discovery_count=0)
    spotify = FakeSpotify()

    await gen.write_tracks(
        user_id=sample_user.id, target_playlist_id="pl", target_playlist_name=None,
        spotify=spotify, db=db_session, result=result,
    )

    assert [len(uris) for _, uris in spotify.added] == [100, 100, 50]


@pytest.mark.asyncio
async def test_write_tracks_empty_list_does_not_touch_spotify(db_session: AsyncSession, sample_user: User):
    result = GenerationResult(tracks=[], total_duration_ms=0, discovery_count=0)
    spotify = FakeSpotify()

    await gen.write_tracks(
        user_id=sample_user.id, target_playlist_id="playlist_xyz", target_playlist_name="My Mix",
        spotify=spotify, db=db_session, result=result,
    )

    assert spotify.replaced == []
    assert spotify.added == []
    assert (await db_session.execute(select(GenerationHistory))).first() is None
