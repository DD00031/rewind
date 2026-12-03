"""Polite HTTP client: minimum interval between requests, retries on 429/503 with Retry-After."""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from rewind import __version__

def user_agent(contact: str | None = None) -> str:
    """MusicBrainz asks for contact info; it is only added when set in config (musicbrainz.contact)."""
    return f"rewind/{__version__} ( {contact or 'self-hosted listening recap'} )"


class PoliteClient:
    def __init__(self, min_interval: float, http: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 contact: str | None = None):
        self.http = http or httpx.Client(timeout=30, follow_redirects=True)
        self.http.headers["User-Agent"] = user_agent(contact)
        self.min_interval = min_interval
        self.sleep, self.clock = sleep, clock
        self._last: float | None = None

    def get(self, url: str, **kw) -> httpx.Response:
        for attempt in range(5):
            if self._last is not None:
                wait = self.min_interval - (self.clock() - self._last)
                if wait > 0:
                    self.sleep(wait)
            try:
                r = self.http.get(url, **kw)
            except httpx.TransportError:
                self._last = self.clock()
                if attempt == 4:
                    raise
                self.sleep(2 ** attempt)
                continue
            self._last = self.clock()
            if r.status_code in (429, 503):
                try:
                    wait = float(r.headers.get("Retry-After", 2 ** attempt))
                except ValueError:
                    wait = 2 ** attempt
                self.sleep(min(wait, 60))
                continue
            return r
        return r
