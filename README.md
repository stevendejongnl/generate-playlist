# Playlist Generator

Multi-user web app that generates curated Spotify playlists from your favourite tracks and playlists.

## How it works

Open the home page and press **Preview mix**. The page first tells you what goes into the mix, in plain words:

- **From**: your source playlists, your single source tracks, and your newest liked songs (default 30, set on *Sources*, 0 turns it off).
- **Without**: everything on your blacklist (tracks and whole playlists).
- **Written to**: your target playlist.

The result is deduplicated and shuffled. The preview shows how many tracks each step added or removed, and warns you when something failed (a source playlist that could not load, or Discovery that Spotify refused). Nothing is written to Spotify until you press **Push to Spotify**, and then exactly the previewed tracks are written.

![Home and preview](docs/screenshots/after-preview.png)

Under **Advanced** you can set a maximum number of tracks or minutes, and add new music as a percentage or a fixed number. New music is popular tracks (at most 2 per artist) by artists in your playlists and liked songs that are not in the mix yet. Spotify closed its recommendations feature for most apps, so this does not use it.

## Features

- **Spotify OAuth login**: your Spotify account is your identity
- **Sources**: playlists, single tracks, and your newest liked songs
- **Blacklist**: block tracks or entire playlists from ever appearing
- **Preview, then push**: see the exact mix and any warnings before it is written
- **Discovery**: optionally add popular tracks by artists already in your mix (percentage or fixed count)
- **Limits**: set max tracks and/or max minutes
- **Skips**: one play log with skips marked and filter chips (All, Skipped, Blocked); block a track with one click. Play history syncs in the background every 30 minutes (`SYNC_INTERVAL_MINUTES`, 0 turns it off)
- **Cover art and History**: under your name in the menu (profile page)

![Sources](docs/screenshots/after-sources.png)

![Skipped Tracks](docs/screenshots/after-skips.png)

## Quick Start

```bash
# Install dependencies
uv sync
npm install

# Build frontend
npm run build

# Configure
cp .env.example .env   # fill in your Spotify credentials

# Run
uv run uvicorn playlist_generator.main:app --port 5000 --reload
```

## Tech Stack

| Layer | Tech |
|-------|------|
| Backend | FastAPI, async SQLAlchemy, SQLite |
| Frontend | Jinja2 + HTMX + TypeScript (Vite) |
| Auth | Spotify OAuth |
| Image gen | Pillow + OpenAI DALL-E (optional) |
| Deploy | Docker, Kubernetes, GitHub Actions |

## Tests

```bash
uv run pytest        # Python tests
npm test             # TypeScript tests
npm run typecheck    # Type checking
```
