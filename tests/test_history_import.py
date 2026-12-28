"""Backfill play history from a Spotify export."""
import json
import zipfile

import pytest
from sqlalchemy import select

from playlist_generator.models.track_cache import PlayHistory, TrackCache
from playlist_generator.services import history_import


def record(track="abc", ts="2020-01-01T10:00:00Z", ms=200_000, end="trackdone", name="Song", artist="Artist"):
    return {
        "ts": ts, "ms_played": ms, "reason_end": end,
        "master_metadata_track_name": name, "master_metadata_album_artist_name": artist,
        "spotify_track_uri": f"spotify:track:{track}" if track else None,
    }


def write_export(tmp_path, records, name="Streaming_History_Audio_2020.json"):
    path = tmp_path / "export.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(f"Spotify Extended Streaming History/{name}", json.dumps(records))
        archive.writestr("Spotify Extended Streaming History/Streaming_History_Video_2020.json", json.dumps([record("video")]))
    return path


async def stored_plays(db):
    return list((await db.execute(select(PlayHistory).order_by(PlayHistory.played_at))).scalars())


@pytest.mark.asyncio
async def test_plays_are_stored_with_percentage_and_skip_flag(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [
        record(ts="2020-01-01T10:00:00Z", ms=200_000),
        record(ts="2020-01-01T10:10:00Z", ms=5_000, end="fwdbtn"),
    ])

    report = await history_import.import_history(sample_user.id, path, db_session)

    full, short = await stored_plays(db_session)
    assert report.imported == 2
    assert (full.actual_play_ms, full.play_percentage, full.was_skipped) == (200_000, 1.0, 0)
    assert (short.actual_play_ms, short.was_skipped) == (5_000, 1)
    assert short.play_percentage == pytest.approx(0.025)


@pytest.mark.asyncio
async def test_only_audio_files_with_real_track_plays_are_read(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [record(), record(track=None), record(ms=0, ts="2020-01-02T10:00:00Z")])

    report = await history_import.import_history(sample_user.id, path, db_session)

    assert (report.records_read, report.not_a_track, report.nothing_played, report.imported) == (3, 1, 1, 1)


@pytest.mark.asyncio
async def test_duplicate_records_in_the_export_are_stored_once(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [record(), record()])

    report = await history_import.import_history(sample_user.id, path, db_session)

    assert (report.duplicate_in_export, report.imported) == (1, 1)


@pytest.mark.asyncio
async def test_a_second_run_stores_nothing_new(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [record(), record(ts="2020-01-02T10:00:00Z")])
    await history_import.import_history(sample_user.id, path, db_session)

    report = await history_import.import_history(sample_user.id, path, db_session)

    assert (report.already_stored, report.imported) == (2, 0)
    assert len(await stored_plays(db_session)) == 2


@pytest.mark.asyncio
async def test_a_play_that_live_sync_stored_with_a_slightly_different_time_is_not_doubled(db_session, sample_user, tmp_path):
    db_session.add(PlayHistory(
        user_id=sample_user.id, spotify_track_id="abc", played_at="2020-01-01T10:00:41.123Z",
        actual_play_ms=200_000, play_percentage=1.0, was_skipped=0,
    ))
    await db_session.commit()
    path = write_export(tmp_path, [record(ts="2020-01-01T10:00:00Z")])

    report = await history_import.import_history(sample_user.id, path, db_session)

    assert (report.already_stored, report.imported) == (1, 0)


@pytest.mark.asyncio
async def test_the_same_track_played_again_later_is_a_new_play(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [record(ts="2020-01-01T10:00:00Z"), record(ts="2020-01-01T10:05:00Z")])

    report = await history_import.import_history(sample_user.id, path, db_session)

    assert report.imported == 2


@pytest.mark.asyncio
async def test_unknown_tracks_get_a_name_and_a_length_from_their_full_plays(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [
        record(ts="2020-01-01T10:00:00Z", ms=199_000),
        record(ts="2020-01-01T11:00:00Z", ms=201_000),
        record(ts="2020-01-01T12:00:00Z", ms=9_000, end="fwdbtn"),
    ])

    report = await history_import.import_history(sample_user.id, path, db_session)

    cached = (await db_session.execute(select(TrackCache))).scalar_one()
    assert report.tracks_added_to_cache == 1
    assert (cached.track_name, cached.artist_name, cached.duration_ms) == ("Song", "Artist", 201_000)


@pytest.mark.asyncio
async def test_a_cached_track_keeps_its_real_length(db_session, sample_user, tmp_path):
    db_session.add(TrackCache(spotify_track_id="abc", track_name="Real", artist_name="Real", duration_ms=300_000))
    await db_session.commit()
    path = write_export(tmp_path, [record(ms=150_000, end="fwdbtn")])

    await history_import.import_history(sample_user.id, path, db_session)

    (play,) = await stored_plays(db_session)
    assert play.play_percentage == 0.5
    assert (await db_session.execute(select(TrackCache.track_name))).scalar_one() == "Real"


@pytest.mark.asyncio
async def test_without_commit_the_caller_can_roll_back(db_session, sample_user, tmp_path):
    path = write_export(tmp_path, [record()])

    report = await history_import.import_history(sample_user.id, path, db_session, commit=False)
    await db_session.rollback()

    assert report.imported == 1
    assert await stored_plays(db_session) == []


@pytest.mark.asyncio
async def test_a_folder_of_extracted_files_works_like_a_zip(db_session, sample_user, tmp_path):
    folder = tmp_path / "extracted"
    folder.mkdir()
    (folder / "Streaming_History_Audio_2020.json").write_text(json.dumps([record()]))

    report = await history_import.import_history(sample_user.id, folder, db_session)

    assert report.imported == 1
