"""Backfill play history from a Spotify "Extended Streaming History" export.

The export is a zip with `Streaming_History_Audio_*.json` files. Each record
holds the end time of a play (`ts`), the milliseconds played and the track.
Podcast and video records, and plays of 0 ms, are not stored.
"""
import json
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.track_cache import PlayHistory, TrackCache
from playlist_generator.services.skips import is_skip

TRACK_URI_PREFIX = "spotify:track:"
AUDIO_FILE_MARKER = "Streaming_History_Audio_"
SAME_PLAY_WINDOW_SECONDS = 120
INSERT_BATCH_SIZE = 5000


@dataclass
class ExportedPlay:
    spotify_track_id: str
    played_at: str
    played_ms: int
    track_name: str | None
    artist_name: str | None
    finished: bool


@dataclass
class ImportReport:
    records_read: int = 0
    not_a_track: int = 0
    nothing_played: int = 0
    duplicate_in_export: int = 0
    already_stored: int = 0
    imported: int = 0
    tracks_added_to_cache: int = 0
    oldest: str | None = None
    newest: str | None = None


def iter_export_records(path: Path) -> Iterator[dict]:
    """Yield every audio record from a zip file or from a folder of json files."""
    if path.is_dir():
        for file in sorted(path.rglob(f"{AUDIO_FILE_MARKER}*.json")):
            yield from json.loads(file.read_text(encoding="utf-8"))
        return
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if AUDIO_FILE_MARKER in name and name.endswith(".json"):
                yield from json.loads(archive.read(name))


def parse_play(record: dict) -> ExportedPlay | None:
    uri = record.get("spotify_track_uri") or ""
    if not uri.startswith(TRACK_URI_PREFIX) or not record.get("ts"):
        return None
    return ExportedPlay(
        spotify_track_id=uri.removeprefix(TRACK_URI_PREFIX),
        played_at=record["ts"],
        played_ms=int(record.get("ms_played") or 0),
        track_name=record.get("master_metadata_track_name"),
        artist_name=record.get("master_metadata_album_artist_name"),
        finished=record.get("reason_end") == "trackdone",
    )


def to_epoch(played_at: str) -> float:
    return datetime.fromisoformat(played_at.replace("Z", "+00:00")).timestamp()


def collect_plays(records: Iterator[dict], report: ImportReport) -> list[ExportedPlay]:
    """Parse records, dropping non-tracks, empty plays and exact duplicates."""
    plays: list[ExportedPlay] = []
    seen: set[tuple[str, str]] = set()
    for record in records:
        report.records_read += 1
        play = parse_play(record)
        if play is None:
            report.not_a_track += 1
        elif play.played_ms <= 0:
            report.nothing_played += 1
        elif (play.spotify_track_id, play.played_at) in seen:
            report.duplicate_in_export += 1
        else:
            seen.add((play.spotify_track_id, play.played_at))
            plays.append(play)
    return plays


def estimate_durations(plays: list[ExportedPlay]) -> dict[str, int]:
    """The longest play that ran to the end is the best length we have for a track."""
    longest: dict[str, int] = {}
    for play in plays:
        if play.finished:
            longest[play.spotify_track_id] = max(longest.get(play.spotify_track_id, 0), play.played_ms)
    return longest


async def load_stored_plays(user_id: str, db: AsyncSession) -> dict[str, list[float]]:
    result = await db.execute(
        select(PlayHistory.spotify_track_id, PlayHistory.played_at).where(PlayHistory.user_id == user_id)
    )
    stored: dict[str, list[float]] = defaultdict(list)
    for track_id, played_at in result.all():
        stored[track_id].append(to_epoch(played_at))
    return stored


def is_already_stored(play: ExportedPlay, stored: dict[str, list[float]]) -> bool:
    """Live sync and the export write the same play with slightly different times."""
    moment = to_epoch(play.played_at)
    return any(abs(moment - other) <= SAME_PLAY_WINDOW_SECONDS for other in stored.get(play.spotify_track_id, []))


async def load_known_durations(db: AsyncSession) -> dict[str, int | None]:
    result = await db.execute(select(TrackCache.spotify_track_id, TrackCache.duration_ms))
    return {track_id: duration for track_id, duration in result.all()}


def build_row(user_id: str, play: ExportedPlay, duration_ms: int | None) -> dict:
    percentage = min(play.played_ms / duration_ms, 1.0) if duration_ms else None
    skipped = percentage is not None and is_skip(percentage, play.played_ms)
    return {
        "user_id": user_id,
        "spotify_track_id": play.spotify_track_id,
        "played_at": play.played_at,
        "actual_play_ms": play.played_ms,
        "play_percentage": percentage,
        "was_skipped": 1 if skipped else 0,
    }


async def add_missing_tracks_to_cache(
    plays: list[ExportedPlay], durations: dict[str, int], known: dict[str, int | None], db: AsyncSession
) -> int:
    added = 0
    for play in plays:
        if play.spotify_track_id in known:
            continue
        known[play.spotify_track_id] = durations.get(play.spotify_track_id)
        db.add(TrackCache(
            spotify_track_id=play.spotify_track_id,
            track_name=play.track_name,
            artist_name=play.artist_name,
            duration_ms=durations.get(play.spotify_track_id),
        ))
        added += 1
    return added


async def insert_rows(rows: list[dict], db: AsyncSession) -> None:
    for start in range(0, len(rows), INSERT_BATCH_SIZE):
        await db.execute(insert(PlayHistory), rows[start:start + INSERT_BATCH_SIZE])


async def import_history(user_id: str, path: Path, db: AsyncSession, commit: bool = True) -> ImportReport:
    """Store the plays of an export that the user's history does not hold yet.

    With commit=False the rows are flushed only, so the caller can roll back.
    """
    report = ImportReport()
    plays = collect_plays(iter_export_records(path), report)
    durations = estimate_durations(plays)
    stored = await load_stored_plays(user_id, db)
    known = await load_known_durations(db)
    new_plays = []
    for play in plays:
        if is_already_stored(play, stored):
            report.already_stored += 1
        else:
            new_plays.append(play)
    report.tracks_added_to_cache = await add_missing_tracks_to_cache(new_plays, durations, known, db)
    rows = [build_row(user_id, play, known.get(play.spotify_track_id) or durations.get(play.spotify_track_id)) for play in new_plays]
    await insert_rows(rows, db)
    await (db.commit() if commit else db.flush())
    report.imported = len(rows)
    if new_plays:
        report.oldest = min(play.played_at for play in new_plays)
        report.newest = max(play.played_at for play in new_plays)
    return report
