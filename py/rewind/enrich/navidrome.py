"""Navidrome via the Subsonic API (token + salt auth): library index, cover art, audio downloads."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx

from rewind.store.db import Store


class SubsonicError(RuntimeError):
    pass


class Subsonic:
    API_VERSION = "1.16.1"

    def __init__(self, url: str, user: str, password: str, http: httpx.Client | None = None):
        self.base = url.rstrip("/") + "/rest"
        self.user, self._password = user, password
        self.http = http or httpx.Client(timeout=60, follow_redirects=True)

    def _auth(self) -> dict:
        salt = secrets.token_hex(8)
        token = hashlib.md5((self._password + salt).encode()).hexdigest()
        return {"u": self.user, "t": token, "s": salt, "v": self.API_VERSION, "c": "rewind", "f": "json"}

    def call(self, endpoint: str, **params) -> dict:
        r = self.http.get(f"{self.base}/{endpoint}", params={**self._auth(), **params})
        r.raise_for_status()
        body = r.json().get("subsonic-response") or {}
        if body.get("status") != "ok":
            err = body.get("error") or {}
            raise SubsonicError(f"{endpoint}: {err.get('message', 'unknown error')} (code {err.get('code')})")
        return body

    def ping(self) -> None:
        self.call("ping")

    def iter_songs(self, page: int = 500) -> Iterator[dict]:
        """Whole library, via search3 with an empty query (supported by Navidrome)."""
        offset = 0
        while True:
            body = self.call("search3", query="", artistCount=0, albumCount=0, songCount=page, songOffset=offset)
            songs = (body.get("searchResult3") or {}).get("song") or []
            yield from songs
            if len(songs) < page:
                return
            offset += page

    def cover(self, cover_id: str, size: int = 600) -> bytes:
        r = self.http.get(f"{self.base}/getCoverArt", params={**self._auth(), "id": cover_id, "size": size})
        r.raise_for_status()
        if not r.headers.get("content-type", "").startswith("image/"):
            raise SubsonicError("getCoverArt did not return an image")
        return r.content

    def download_url(self, song_id: str) -> str:
        """A one-off authenticated URL ffmpeg can read (and seek in) directly."""
        return str(httpx.URL(f"{self.base}/download", params={**self._auth(), "id": song_id}))

    def download(self, song_id: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.http.stream("GET", f"{self.base}/download", params={**self._auth(), "id": song_id}) as r:
            r.raise_for_status()
            if r.headers.get("content-type", "").startswith(("text/xml", "application/json")):
                raise SubsonicError("download returned an error document")
            with dest.open("wb") as fh:
                for chunk in r.iter_bytes(1 << 16):
                    fh.write(chunk)
        return dest


def sync_library(store: Store, nd: Subsonic, progress: Callable[[int], None] | None = None) -> int:
    rows = []
    for s in nd.iter_songs():
        mbid = s.get("musicBrainzId") or None
        rows.append((str(s["id"]), s.get("title"), s.get("displayArtist") or s.get("artist"), s.get("album"),
                     s.get("albumId"), int(s["duration"]) * 1000 if s.get("duration") else None, s.get("path"),
                     mbid, s.get("coverArt"), s.get("year"), s.get("genre"), s.get("suffix")))
        if progress and len(rows) % 500 == 0:
            progress(len(rows))
    con = store.con
    con.execute("BEGIN")
    con.execute("DELETE FROM nd_songs")
    if rows:
        con.executemany("INSERT OR REPLACE INTO nd_songs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute("COMMIT")
    return len(rows)
