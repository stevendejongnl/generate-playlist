"""Command line: backfill a user's play history from Spotify export zips.

    python -m playlist_generator.import_history [--user SPOTIFY_USER_ID] [--dry-run] EXPORT.zip ...

The first run stores plays. Run it again with more zips or the same zips: plays that
are stored already are skipped. A zip without audio history files adds nothing.
"""
import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.database import async_session_factory
from playlist_generator.models import User
from playlist_generator.services.history_import import ImportReport, import_history


async def find_user(spotify_user_id: str | None, db: AsyncSession) -> User:
    users = (await db.execute(select(User))).scalars().all()
    if spotify_user_id:
        users = [user for user in users if user.spotify_user_id == spotify_user_id]
    if len(users) != 1:
        names = ", ".join(user.spotify_user_id for user in (await db.execute(select(User))).scalars())
        sys.exit(f"Expected one user, found {len(users)}. Pass --user. Known users: {names or 'none'}")
    return users[0]


def print_report(path: Path, report: ImportReport) -> None:
    print(f"{path.name}: {report.records_read} records read")
    print(f"  not a track: {report.not_a_track}, nothing played: {report.nothing_played}, "
          f"duplicate in export: {report.duplicate_in_export}")
    print(f"  already stored: {report.already_stored}")
    print(f"  imported: {report.imported} ({report.oldest} .. {report.newest})")
    print(f"  tracks added to cache: {report.tracks_added_to_cache}")


async def run(paths: list[Path], spotify_user_id: str | None, dry_run: bool) -> None:
    async with async_session_factory() as db:
        user = await find_user(spotify_user_id, db)
        for path in paths:
            report = await import_history(user.id, path, db, commit=not dry_run)
            print_report(path, report)
        if dry_run:
            await db.rollback()
            print("Dry run: nothing was stored.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--user", help="Spotify user id, needed when the database has more than one user")
    parser.add_argument("--dry-run", action="store_true", help="count what would be stored, store nothing")
    arguments = parser.parse_args()
    asyncio.run(run(arguments.paths, arguments.user, arguments.dry_run))


if __name__ == "__main__":
    main()
