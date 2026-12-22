"""A hand-written stand-in for spotipy.Spotify, injected into the services.

It records the calls the code under test makes, and it can be told to fail.
No mocking or patching: the services receive it as their `spotify` argument.
"""


def api_track(track_id: str, name: str | None = None, artist: str = "Artist", duration_ms: int = 200_000) -> dict:
    return {
        "id": track_id,
        "name": name or track_id,
        "artists": [{"name": artist}],
        "duration_ms": duration_ms,
    }


class FakeSpotify:
    def __init__(
        self,
        playlists: dict[str, list[dict]] | None = None,
        failing_playlists: set[str] | None = None,
        liked: list[dict] | None = None,
        liked_error: Exception | None = None,
        recommendations: list[dict] | None = None,
        recommendations_error: Exception | None = None,
    ) -> None:
        self.playlists = playlists or {}
        self.failing_playlists = failing_playlists or set()
        self.liked = liked or []
        self.liked_error = liked_error
        self.recommendation_tracks = recommendations or []
        self.recommendations_error = recommendations_error
        self.liked_limits: list[int] = []
        self.replaced: list[tuple[str, list[str]]] = []
        self.added: list[tuple[str, list[str]]] = []

    def playlist_tracks(self, playlist_id: str, fields: str | None = None) -> dict:
        if playlist_id in self.failing_playlists:
            raise RuntimeError(f"playlist {playlist_id} not found")
        items = [{"track": t} for t in self.playlists.get(playlist_id, [])]
        return {"items": items, "next": None}

    def next(self, results: dict) -> dict:
        return {"items": [], "next": None}

    def current_user_saved_tracks(self, limit: int = 20, offset: int = 0) -> dict:
        if self.liked_error:
            raise self.liked_error
        self.liked_limits.append(limit)
        return {"items": [{"track": t} for t in self.liked[:limit]], "next": None}

    def recommendations(self, seed_tracks: list[str], limit: int = 20) -> dict:
        if self.recommendations_error:
            raise self.recommendations_error
        return {"tracks": self.recommendation_tracks[:limit]}

    def playlist_replace_items(self, playlist_id: str, items: list[str]) -> None:
        self.replaced.append((playlist_id, items))

    def playlist_add_items(self, playlist_id: str, items: list[str]) -> None:
        self.added.append((playlist_id, items))
