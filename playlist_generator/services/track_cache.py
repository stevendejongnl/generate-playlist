"""Track metadata cache — stores every track we see to avoid repeat API calls."""
import asyncio
import logging
import time

import spotipy
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.track_cache import PlayHistory, TrackCache

logger = logging.getLogger(__name__)

# Cache entries older than this are refreshed on next access
CACHE_TTL_SECONDS = 60 * 60 * 24 * 30  # 30 days
TRACKS_PER_REQUEST = 50  # Spotify limit for the several-tracks call


async def get_cached(
    spotify_track_id: str, db: AsyncSession
) -> TrackCache | None:
    """Get a track from cache if it exists and is fresh."""
    result = await db.execute(
        select(TrackCache).where(TrackCache.spotify_track_id == spotify_track_id)
    )
    cached = result.scalar_one_or_none()
    if cached and (time.time() - cached.fetched_at) < CACHE_TTL_SECONDS:
        return cached
    return None


async def get_known(
    spotify_track_id: str, db: AsyncSession
) -> TrackCache | None:
    """Get a track that has a name, however old the cache row is.

    Track names do not change, so an expired row is still good for display.
    `get_cached` stays the check for when to refresh.
    """
    result = await db.execute(
        select(TrackCache).where(TrackCache.spotify_track_id == spotify_track_id)
    )
    cached = result.scalar_one_or_none()
    if cached and cached.track_name:
        return cached
    return None


async def find_unnamed_track_ids(user_id: str, db: AsyncSession) -> list[str]:
    """Track ids in the user's play history that have no cached name."""
    played = select(PlayHistory.spotify_track_id).where(PlayHistory.user_id == user_id).distinct()
    named = select(TrackCache.spotify_track_id).where(TrackCache.track_name.is_not(None))
    result = await db.execute(played.where(PlayHistory.spotify_track_id.not_in(named)))
    return list(result.scalars().all())


async def backfill_names(
    user_id: str, spotify: spotipy.Spotify, db: AsyncSession
) -> int:
    """Fetch names from Spotify for played tracks that have none. Returns how many were filled."""
    unnamed = await find_unnamed_track_ids(user_id, db)
    filled = 0
    for start in range(0, len(unnamed), TRACKS_PER_REQUEST):
        batch = unnamed[start:start + TRACKS_PER_REQUEST]
        try:
            response = await asyncio.to_thread(spotify.tracks, batch)
        except Exception as error:
            logger.warning("Could not fetch %d track names from Spotify: %s", len(batch), error)
            break
        found = [track for track in response.get("tracks", []) if track]
        await bulk_cache_from_api_response(found, db)
        filled += len(found)
    return filled


async def get_or_fetch(
    spotify_track_id: str, spotify: spotipy.Spotify, db: AsyncSession
) -> TrackCache:
    """Get track metadata from cache, or fetch from Spotify and cache it."""
    cached = await get_cached(spotify_track_id, db)
    if cached:
        return cached

    # Fetch from Spotify
    try:
        data = await asyncio.to_thread(spotify.track, spotify_track_id)
        artists = data.get("artists", [])
        images = data.get("album", {}).get("images", [])

        track = TrackCache(
            spotify_track_id=spotify_track_id,
            track_name=data.get("name"),
            artist_name=", ".join(a["name"] for a in artists) if artists else None,
            duration_ms=data.get("duration_ms"),
            album_image_url=images[0]["url"] if images else None,
        )
    except Exception:
        logger.warning("Failed to fetch track %s from Spotify", spotify_track_id)
        track = TrackCache(spotify_track_id=spotify_track_id)

    # Upsert
    result = await db.execute(
        select(TrackCache).where(TrackCache.spotify_track_id == spotify_track_id)
    )
    existing = result.scalar_one_or_none()
    if existing:
        existing.track_name = track.track_name
        existing.artist_name = track.artist_name
        existing.duration_ms = track.duration_ms
        existing.album_image_url = track.album_image_url
        existing.fetched_at = time.time()
        await db.commit()
        return existing

    db.add(track)
    await db.commit()
    await db.refresh(track)
    return track


async def bulk_cache_from_api_response(
    tracks: list[dict], db: AsyncSession
) -> None:
    """Cache track metadata from a Spotify API response (e.g., recently_played items).
    This avoids individual API calls later."""
    for t in tracks:
        if not t.get("id"):
            continue

        result = await db.execute(
            select(TrackCache).where(TrackCache.spotify_track_id == t["id"])
        )
        existing = result.scalar_one_or_none()

        artists = t.get("artists", [])
        images = t.get("album", {}).get("images", [])

        if existing:
            existing.track_name = t.get("name")
            existing.artist_name = ", ".join(a["name"] for a in artists) if artists else None
            existing.duration_ms = t.get("duration_ms")
            existing.album_image_url = images[0]["url"] if images else None
            existing.fetched_at = time.time()
        else:
            db.add(TrackCache(
                spotify_track_id=t["id"],
                track_name=t.get("name"),
                artist_name=", ".join(a["name"] for a in artists) if artists else None,
                duration_ms=t.get("duration_ms"),
                album_image_url=images[0]["url"] if images else None,
            ))

    await db.commit()
