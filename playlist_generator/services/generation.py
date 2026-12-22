import asyncio
import logging
import math
import random
from dataclasses import dataclass, field

import spotipy
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.base_list import BaseTrack, BasePlaylist
from playlist_generator.models.blacklist import BlacklistTrack, BlacklistPlaylist
from playlist_generator.models.history import GenerationHistory, GenerationHistoryTrack
from playlist_generator.models.user import User

logger = logging.getLogger(__name__)


@dataclass
class TrackInfo:
    spotify_id: str
    name: str
    artist: str
    duration_ms: int
    is_discovery: bool = False
    artist_ids: tuple[str, ...] = ()


@dataclass
class CollectedSources:
    tracks: list[TrackInfo]
    liked_count: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class GenerationResult:
    tracks: list[TrackInfo]
    total_duration_ms: int
    discovery_count: int
    # How the mix came to be, so the preview can explain it.
    source_count: int = 0  # unique tracks found in sources (incl. liked), before the blacklist
    liked_count: int = 0  # how many of those came from liked songs
    blocked_count: int = 0  # removed by the blacklist
    limited_count: int = 0  # dropped by max tracks / max minutes
    warnings: list[str] = field(default_factory=list)


async def _fetch_playlist_tracks(
    playlist_id: str, spotify: spotipy.Spotify
) -> list[dict]:
    """Fetch all tracks from a Spotify playlist, handling pagination."""
    all_tracks: list[dict] = []
    results = await asyncio.to_thread(
        spotify.playlist_tracks, playlist_id, fields="items(track(id,name,artists,duration_ms)),next"
    )
    while results:
        for item in results.get("items", []):
            track = item.get("track")
            if track and track.get("id"):
                all_tracks.append(track)
        if results.get("next"):
            results = await asyncio.to_thread(spotify.next, results)
        else:
            break
    return all_tracks


def _track_from_api(track: dict, is_discovery: bool = False) -> TrackInfo:
    artists = track.get("artists") or []
    return TrackInfo(
        spotify_id=track["id"],
        name=track.get("name", ""),
        artist=", ".join(a["name"] for a in artists),
        duration_ms=track.get("duration_ms", 0),
        is_discovery=is_discovery,
        artist_ids=tuple(a["id"] for a in artists if a.get("id")),
    )


async def _fetch_liked_tracks(count: int, spotify: spotipy.Spotify) -> list[dict]:
    """Fetch the newest liked songs. Spotify allows at most 50 per request."""
    liked: list[dict] = []
    offset = 0
    while len(liked) < count:
        page = await asyncio.to_thread(
            spotify.current_user_saved_tracks, limit=min(50, count - len(liked)), offset=offset
        )
        items = page.get("items", [])
        for item in items:
            track = item.get("track")
            if track and track.get("id"):
                liked.append(track)
        if not items or not page.get("next"):
            break
        offset += len(items)
    return liked[:count]


async def _collect_liked_tracks(
    liked_songs_count: int, spotify: spotipy.Spotify, seen: set[str], pool: list[TrackInfo]
) -> tuple[int, list[str]]:
    """Add the newest liked songs to the pool. Returns (added count, warnings)."""
    if liked_songs_count <= 0:
        return 0, []
    try:
        liked = await _fetch_liked_tracks(liked_songs_count, spotify)
    except Exception:
        logger.warning("Failed to fetch liked songs", exc_info=True)
        return 0, ["Could not load your liked songs. Spotify did not answer, or the app has no access to your library."]
    added = 0
    for track in liked:
        if track["id"] not in seen:
            seen.add(track["id"])
            pool.append(_track_from_api(track))
            added += 1
    return added, []


async def _collect_base_tracks(
    user_id: str, spotify: spotipy.Spotify, db: AsyncSession, liked_songs_count: int = 0
) -> CollectedSources:
    """Collect tracks from the user's sources: single tracks, playlists and liked songs."""
    pool: list[TrackInfo] = []
    seen: set[str] = set()
    warnings: list[str] = []

    result = await db.execute(select(BaseTrack).where(BaseTrack.user_id == user_id))
    for bt in result.scalars().all():
        if bt.spotify_track_id not in seen:
            seen.add(bt.spotify_track_id)
            pool.append(TrackInfo(
                spotify_id=bt.spotify_track_id,
                name=bt.track_name or "",
                artist=bt.artist_name or "",
                duration_ms=bt.duration_ms or 0,
            ))

    result = await db.execute(select(BasePlaylist).where(BasePlaylist.user_id == user_id))
    for bp in result.scalars().all():
        try:
            tracks = await _fetch_playlist_tracks(bp.spotify_playlist_id, spotify)
        except Exception:
            logger.warning("Failed to fetch tracks from playlist %s", bp.spotify_playlist_id)
            name = bp.playlist_name or bp.spotify_playlist_id
            warnings.append(f'Source playlist "{name}" could not be loaded and was skipped.')
            continue
        for t in tracks:
            if t["id"] not in seen:
                seen.add(t["id"])
                pool.append(_track_from_api(t))

    liked_count, liked_warnings = await _collect_liked_tracks(liked_songs_count, spotify, seen, pool)
    warnings.extend(liked_warnings)

    return CollectedSources(tracks=pool, liked_count=liked_count, warnings=warnings)


async def _build_blacklist_set(
    user_id: str, spotify: spotipy.Spotify, db: AsyncSession
) -> tuple[set[str], list[str]]:
    """Build a set of all blacklisted track IDs, plus warnings for playlists that failed."""
    blocked: set[str] = set()
    warnings: list[str] = []

    # Individually blacklisted tracks
    result = await db.execute(
        select(BlacklistTrack.spotify_track_id).where(BlacklistTrack.user_id == user_id)
    )
    for (track_id,) in result.all():
        blocked.add(track_id)

    # Tracks from blacklisted playlists
    result = await db.execute(
        select(BlacklistPlaylist).where(BlacklistPlaylist.user_id == user_id)
    )
    for bp in result.scalars().all():
        try:
            tracks = await _fetch_playlist_tracks(bp.spotify_playlist_id, spotify)
            for t in tracks:
                if t.get("id"):
                    blocked.add(t["id"])
        except Exception:
            logger.warning("Failed to fetch blacklist playlist %s", bp.spotify_playlist_id)
            name = bp.playlist_name or bp.spotify_playlist_id
            warnings.append(f'Blocked playlist "{name}" could not be loaded, so its tracks are not blocked.')

    return blocked, warnings


DISCOVERY_MARKET = "NL"
DISCOVERY_TRACKS_PER_ARTIST = 2
DISCOVERY_MAX_ARTIST_LOOKUPS = 40


def _artists_in_pool(pool: list[TrackInfo]) -> list[str]:
    artist_ids = {artist_id for track in pool for artist_id in track.artist_ids}
    shuffled = list(artist_ids)
    random.shuffle(shuffled)
    return shuffled


async def _get_artist_tracks(
    seed_pool: list[TrackInfo],
    blacklist: set[str],
    count: int,
    spotify: spotipy.Spotify,
) -> tuple[list[TrackInfo], list[str]]:
    """Get discovery tracks: popular tracks by artists in the mix that are not in the mix yet.

    Spotify closed its recommendations call for most apps, so this uses artist top tracks.
    Returns (tracks, warnings). A failing or empty answer is reported, not hidden."""
    if not seed_pool or count <= 0:
        return [], []

    artist_ids = _artists_in_pool(seed_pool)
    if not artist_ids:
        return [], [
            "Discovery needs artists from your playlists or liked songs. "
            "Tracks added one by one have none, so there was nothing to look up."
        ]

    discovery: list[TrackInfo] = []
    taken = {t.spotify_id for t in seed_pool} | blacklist

    for artist_id in artist_ids[:DISCOVERY_MAX_ARTIST_LOOKUPS]:
        if len(discovery) >= count:
            break
        try:
            result = await asyncio.to_thread(spotify.artist_top_tracks, artist_id, DISCOVERY_MARKET)
        except Exception:
            logger.warning("Artist top tracks call failed for %s", artist_id, exc_info=True)
            return discovery, [
                "Discovery failed: Spotify refused the request for tracks by artists in your mix."
            ]
        fresh = [t for t in result.get("tracks", []) if t.get("id") and t["id"] not in taken]
        random.shuffle(fresh)
        for track in fresh[:DISCOVERY_TRACKS_PER_ARTIST]:
            if len(discovery) >= count:
                break
            taken.add(track["id"])
            discovery.append(_track_from_api(track, is_discovery=True))

    if not discovery:
        return [], ["Discovery found no new tracks. The artists in your mix have nothing that is not in it already."]
    return discovery, []


def _apply_limits(
    tracks: list[TrackInfo],
    max_tracks: int | None,
    max_minutes: int | None,
) -> list[TrackInfo]:
    """Truncate the track list based on max_tracks and/or max_minutes."""
    result: list[TrackInfo] = []
    total_ms = 0
    max_ms = max_minutes * 60_000 if max_minutes else None

    for track in tracks:
        if max_tracks and len(result) >= max_tracks:
            break
        if max_ms and total_ms + track.duration_ms > max_ms:
            break
        result.append(track)
        total_ms += track.duration_ms

    return result


async def preview(
    user_id: str,
    spotify: spotipy.Spotify,
    db: AsyncSession,
    max_tracks: int | None = None,
    max_minutes: int | None = None,
    discovery_mode: str | None = None,
    discovery_value: float | None = None,
) -> GenerationResult:
    """Run the full generation pipeline without writing to Spotify."""
    user = await db.get(User, user_id)
    liked_songs_count = user.liked_songs_count if user else 0

    sources = await _collect_base_tracks(user_id, spotify, db, liked_songs_count)
    blacklist, blacklist_warnings = await _build_blacklist_set(user_id, spotify, db)
    warnings = sources.warnings + blacklist_warnings

    filtered = [t for t in sources.tracks if t.spotify_id not in blacklist]

    discovery_tracks: list[TrackInfo] = []
    if discovery_mode and discovery_value and discovery_value > 0:
        if discovery_mode == "percentage":
            discovery_count = max(1, int(len(filtered) * discovery_value / 100))
        else:  # fixed
            discovery_count = int(discovery_value)
        discovery_tracks, discovery_warnings = await _get_artist_tracks(
            filtered, blacklist, discovery_count, spotify
        )
        warnings.extend(discovery_warnings)

    combined = filtered + discovery_tracks
    random.shuffle(combined)
    final = _apply_limits(combined, max_tracks, max_minutes)

    return GenerationResult(
        tracks=final,
        total_duration_ms=sum(t.duration_ms for t in final),
        discovery_count=sum(1 for t in final if t.is_discovery),
        source_count=len(sources.tracks),
        liked_count=sources.liked_count,
        blocked_count=len(sources.tracks) - len(filtered),
        limited_count=len(combined) - len(final),
        warnings=warnings,
    )


async def write_tracks(
    user_id: str,
    target_playlist_id: str,
    target_playlist_name: str | None,
    spotify: spotipy.Spotify,
    db: AsyncSession,
    result: GenerationResult,
    max_tracks: int | None = None,
    max_minutes: int | None = None,
    discovery_mode: str | None = None,
    discovery_value: float | None = None,
) -> GenerationResult:
    """Write an already-decided track list (e.g. from a preview) to the target
    Spotify playlist and record it in history. Does not re-run generation, so
    the tracks written are exactly the tracks the caller previewed."""
    if not result.tracks:
        return result

    # Clear the target playlist
    track_uris = [f"spotify:track:{t.spotify_id}" for t in result.tracks]
    await asyncio.to_thread(
        spotify.playlist_replace_items, target_playlist_id, []
    )

    # Add in chunks of 100
    for i in range(0, len(track_uris), 100):
        chunk = track_uris[i : i + 100]
        await asyncio.to_thread(
            spotify.playlist_add_items, target_playlist_id, chunk
        )

    # Record history with individual tracks
    history = GenerationHistory(
        user_id=user_id,
        target_playlist_id=target_playlist_id,
        target_playlist_name=target_playlist_name,
        track_count=len(result.tracks),
        total_duration_ms=result.total_duration_ms,
        discovery_count=result.discovery_count,
        max_tracks_param=max_tracks,
        max_minutes_param=max_minutes,
        discovery_mode=discovery_mode,
        discovery_value=discovery_value,
    )
    db.add(history)
    await db.flush()  # get the history.id

    for i, track in enumerate(result.tracks):
        db.add(GenerationHistoryTrack(
            generation_id=history.id,
            spotify_track_id=track.spotify_id,
            track_name=track.name,
            artist_name=track.artist,
            duration_ms=track.duration_ms,
            is_discovery=1 if track.is_discovery else 0,
            position=i,
        ))
    await db.commit()

    return result
