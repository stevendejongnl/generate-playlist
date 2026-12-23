import logging
from typing import Annotated

import spotipy
from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import HTMLResponse, Response

from playlist_generator.database import get_db
from playlist_generator.dependencies import get_current_user, get_spotify
from playlist_generator.models.user import User
from playlist_generator.services import blacklist as blacklist_service
from playlist_generator.services import skips as skips_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/skips", tags=["skips"])

templates: Jinja2Templates | None = None


def set_templates(t: Jinja2Templates) -> None:
    global templates
    templates = t


FILTERS = ("all", "skipped", "blocked")
LOG_LIMIT = 200


def pick_filter(name: str) -> str:
    return name if name in FILTERS else "skipped"


def filter_plays(plays: list, name: str, blocked_ids: set[str]) -> list:
    if name == "skipped":
        return [play for play in plays if play.was_skipped]
    if name == "blocked":
        return [play for play in plays if play.spotify_id in blocked_ids]
    return plays


@router.get("/log")
async def play_log(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    spotify: Annotated[spotipy.Spotify, Depends(get_spotify)],
    db: Annotated[AsyncSession, Depends(get_db)],
    filter: str = "skipped",
    sync: int = 0,
) -> Response:
    """Optionally sync the latest plays, then show the play log with one filter applied."""
    assert templates is not None
    if sync:
        await skips_service.sync_play_history(user.id, spotify, db, pages=1)
    plays = await skips_service.get_play_history(user.id, db, limit=LOG_LIMIT)
    blocked_ids = {track.spotify_track_id for track in await blacklist_service.get_tracks(user.id, db)}
    stats = await skips_service.get_history_stats(user.id, db)
    active = pick_filter(filter)
    counts = {name: len(filter_plays(plays, name, blocked_ids)) for name in FILTERS}
    return templates.TemplateResponse(
        request, "partials/play_log.html",
        {
            "plays": filter_plays(plays, active, blocked_ids),
            "blocked_ids": blocked_ids,
            "active": active,
            "counts": counts,
            "stats": stats,
            "last_play": plays[0].played_at if plays else None,
        },
    )
