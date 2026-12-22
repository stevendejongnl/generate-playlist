from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.models.base_list import BasePlaylist, BaseTrack
from playlist_generator.models.blacklist import BlacklistPlaylist, BlacklistTrack
from playlist_generator.models.target import TargetPlaylist
from playlist_generator.models.user import User


@dataclass
class SetupSummary:
    """What goes into the mix and where it goes, in numbers, for the home page."""

    source_playlists: int
    source_tracks: int
    liked_songs: int
    blocked_playlists: int
    blocked_tracks: int
    targets: list[TargetPlaylist]

    @property
    def has_sources(self) -> bool:
        return bool(self.source_playlists or self.source_tracks or self.liked_songs)

    @property
    def default_target(self) -> TargetPlaylist | None:
        for target in self.targets:
            if target.is_default:
                return target
        return self.targets[0] if self.targets else None

    @property
    def ready(self) -> bool:
        return self.has_sources and bool(self.targets)


async def count_rows(model, user_id: str, db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count()).select_from(model).where(model.user_id == user_id)
    )
    return result.scalar_one()


async def summarize(user: User, db: AsyncSession) -> SetupSummary:
    result = await db.execute(
        select(TargetPlaylist)
        .where(TargetPlaylist.user_id == user.id)
        .order_by(TargetPlaylist.is_default.desc(), TargetPlaylist.added_at.desc())
    )
    return SetupSummary(
        source_playlists=await count_rows(BasePlaylist, user.id, db),
        source_tracks=await count_rows(BaseTrack, user.id, db),
        liked_songs=user.liked_songs_count,
        blocked_playlists=await count_rows(BlacklistPlaylist, user.id, db),
        blocked_tracks=await count_rows(BlacklistTrack, user.id, db),
        targets=list(result.scalars().all()),
    )
