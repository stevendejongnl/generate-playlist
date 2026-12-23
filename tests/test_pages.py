"""Render the real pages through the app. Dependencies are injected with FastAPI overrides."""
import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from playlist_generator.database import get_db
from playlist_generator.dependencies import get_current_user, get_current_user_or_none, get_spotify
from playlist_generator.main import app
from playlist_generator.models.base_list import BasePlaylist, BaseTrack
from playlist_generator.models.target import TargetPlaylist
from playlist_generator.models.user import User
from tests.fake_spotify import FakeSpotify, api_track


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, sample_user: User):
    spotify = FakeSpotify()

    async def db_override():
        yield db_session

    async def user_override():
        return sample_user

    async def spotify_override():
        return spotify

    app.dependency_overrides[get_db] = db_override
    app.dependency_overrides[get_current_user] = user_override
    app.dependency_overrides[get_current_user_or_none] = user_override
    app.dependency_overrides[get_spotify] = spotify_override
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.spotify = spotify  # type: ignore[attr-defined]
        yield http_client
    app.dependency_overrides.clear()


async def add_target(db: AsyncSession, user: User, name: str = "My Mix", is_default: int = 1) -> TargetPlaylist:
    target = TargetPlaylist(
        user_id=user.id, spotify_playlist_id=f"pl_{name}", playlist_name=name, is_default=is_default
    )
    db.add(target)
    await db.commit()
    return target


@pytest.mark.asyncio
async def test_home_asks_for_a_target_first(client: httpx.AsyncClient):
    response = await client.get("/")

    assert response.status_code == 200
    assert "Choose a target playlist" in response.text
    assert "disabled" in response.text


@pytest.mark.asyncio
async def test_home_asks_for_a_source_when_there_is_none(client, db_session, sample_user):
    sample_user.liked_songs_count = 0
    await add_target(db_session, sample_user)

    response = await client.get("/")

    assert "Add a source" in response.text


@pytest.mark.asyncio
async def test_home_summarises_the_setup(client, db_session, sample_user):
    await add_target(db_session, sample_user, "Daily Mix")
    db_session.add(BasePlaylist(user_id=sample_user.id, spotify_playlist_id="p1", playlist_name="One"))
    db_session.add(BaseTrack(user_id=sample_user.id, spotify_track_id="t1"))
    await db_session.commit()

    response = await client.get("/")

    text = response.text
    assert "1 playlist<" in text
    assert "1 single track<" in text
    assert "30 newest liked songs" in text
    assert "Daily Mix" in text
    assert "disabled" not in text.split("Preview mix")[0].rsplit("<button", 1)[1]


@pytest.mark.asyncio
async def test_home_hides_target_picker_with_one_target(client, db_session, sample_user):
    await add_target(db_session, sample_user)

    response = await client.get("/")

    assert 'id="target-select"' not in response.text
    assert 'type="hidden" name="target_id"' in response.text


@pytest.mark.asyncio
async def test_home_shows_target_picker_with_several_targets(client, db_session, sample_user):
    await add_target(db_session, sample_user, "A", 1)
    await add_target(db_session, sample_user, "B", 0)

    response = await client.get("/")

    assert 'id="target-select"' in response.text


@pytest.mark.asyncio
async def test_generate_url_redirects_home(client: httpx.AsyncClient):
    response = await client.get("/generate")

    assert response.status_code == 303
    assert response.headers["location"] == "/"


@pytest.mark.asyncio
async def test_nav_has_five_items_and_no_cover_or_history(client, db_session, sample_user):
    await add_target(db_session, sample_user)

    response = await client.get("/")
    nav = response.text.split("<nav>")[1].split("</nav>")[0]

    assert nav.count("<a ") == 6  # Generate, Sources, Blacklist, Targets, Skips, profile
    assert "/cover-image" not in nav
    assert "/history" not in nav


@pytest.mark.asyncio
async def test_profile_links_to_history_and_cover(client: httpx.AsyncClient):
    response = await client.get("/profile")

    assert 'href="/history"' in response.text
    assert 'href="/cover-image"' in response.text


@pytest.mark.asyncio
async def test_preview_shows_breakdown_and_warnings(client, db_session, sample_user):
    target = await add_target(db_session, sample_user)
    sample_user.liked_songs_count = 0
    db_session.add(BaseTrack(user_id=sample_user.id, spotify_track_id="t1", track_name="One", duration_ms=1000))
    db_session.add(BasePlaylist(user_id=sample_user.id, spotify_playlist_id="gone", playlist_name="Gone"))
    await db_session.commit()
    client.spotify.failing_playlists.add("gone")

    response = await client.post("/api/generate/preview", data={"target_id": target.id})

    assert response.status_code == 200
    assert "1 found in your sources" in response.text
    assert 'Source playlist &#34;Gone&#34; could not be loaded' in response.text


@pytest.mark.asyncio
async def test_preview_of_empty_mix_disables_push(client, db_session, sample_user):
    target = await add_target(db_session, sample_user)
    sample_user.liked_songs_count = 0
    await db_session.commit()

    response = await client.post("/api/generate/preview", data={"target_id": target.id})

    assert "The mix is empty" in response.text
    assert "disabled" in response.text


@pytest.mark.asyncio
async def test_liked_count_endpoint_saves_value(client, sample_user):
    response = await client.post("/api/base-list/liked-count", data={"liked_songs_count": "12"})

    assert response.status_code == 200
    assert "12 newest liked songs" in response.text
    assert sample_user.liked_songs_count == 12


@pytest.mark.asyncio
async def test_liked_count_zero_says_it_is_off(client, sample_user):
    response = await client.post("/api/base-list/liked-count", data={"liked_songs_count": "0"})

    assert "not used" in response.text
    assert sample_user.liked_songs_count == 0


@pytest.mark.asyncio
async def test_sources_page_shows_liked_setting(client, sample_user):
    sample_user.liked_songs_count = 45

    response = await client.get("/base-list")

    assert 'value="45"' in response.text
    assert "Add a source" in response.text


@pytest.mark.asyncio
async def test_blacklist_page_renders_single_add_panel(client):
    response = await client.get("/blacklist")

    assert response.status_code == 200
    assert response.text.count('id="browse-panel"') == 1
    assert "Block something" in response.text


@pytest.mark.asyncio
async def test_block_button_on_skipped_track_points_at_nothing_missing(client, db_session, sample_user):
    from playlist_generator.models.track_cache import PlayHistory, TrackCache

    db_session.add(TrackCache(spotify_track_id="skipme", track_name="Skip Me", artist_name="A", duration_ms=1))
    db_session.add(PlayHistory(
        user_id=sample_user.id, spotify_track_id="skipme", played_at="2026-05-10T10:18:00Z",
        actual_play_ms=1000, play_percentage=0.0, was_skipped=1,
    ))
    await db_session.commit()

    response = await client.get("/api/skips/detect")

    assert "Skip Me" in response.text
    assert 'hx-post="/api/blacklist/tracks"' in response.text
    assert "hx-target" not in response.text


@pytest.mark.asyncio
async def test_blocking_a_track_by_id_adds_it_to_the_blacklist(client, db_session, sample_user):
    from sqlalchemy import select

    from playlist_generator.models.blacklist import BlacklistTrack

    client.spotify.known_tracks["skipme"] = api_track("skipme", name="Skip Me")

    response = await client.post("/api/blacklist/tracks", data={"value": "skipme"})

    assert response.status_code == 200
    rows = (await db_session.execute(select(BlacklistTrack).where(BlacklistTrack.user_id == sample_user.id))).scalars().all()
    assert [row.spotify_track_id for row in rows] == ["skipme"]


@pytest.mark.asyncio
async def test_skips_page_loads_history_only_after_the_sync(client: httpx.AsyncClient):
    page = await client.get("/skips")
    detect = await client.get("/api/skips/detect")
    sync = await client.post("/api/skips/sync")

    assert 'hx-trigger="history-loaded from:body"' in page.text
    assert detect.headers["HX-Trigger"] == "history-loaded"
    assert sync.headers["HX-Trigger"] == "history-synced"
