"""ListenBrainz API sync: full backfill (resumable) plus incremental catch-up.

GET /1/user/{user}/listens returns listens in descending order; max_ts is exclusive.
State in sync_state:
  lb_api.newest          newest listened_at seen by a finished catch-up / first backfill page
  lb_api.backfill_cursor oldest listened_at fetched so far (resume point)
  lb_api.backfill_done   "1" once the beginning of history was reached
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from rewind import __version__
from rewind.ingest.parse import parse_listen
from rewind.store.db import Store
from rewind.store.origin import OriginClassifier

USER_AGENT = f"rewind/{__version__} ( self-hosted listening recap )"


class LBClient:
    def __init__(
        self,
        base_url: str,
        token: str | None,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        min_interval: float = 1.0,
    ):
        headers = {"User-Agent": USER_AGENT}
        if token:
            headers["Authorization"] = f"Token {token}"
        self.http = http or httpx.Client(timeout=30)
        self.http.headers.update(headers)
        self.base = base_url.rstrip("/")
        self.sleep = sleep
        self.clock = clock
        self.min_interval = min_interval
        self._last = None

    def _get(self, path: str, params: dict | None = None) -> httpx.Response:
        return self._request("GET", path, params=params)

    def _request(self, method: str, path: str, params: dict | None = None, json: dict | None = None) -> httpx.Response:
        for _attempt in range(6):
            if self._last is not None:
                wait = self.min_interval - (self.clock() - self._last)
                if wait > 0:
                    self.sleep(wait)
            r = self.http.request(method, f"{self.base}{path}", params=params, json=json)
            self._last = self.clock()
            if r.status_code == 429:
                self.sleep(_reset_in(r, default=10.0) + 0.5)
                continue
            if r.status_code in (204, 404) and method == "GET" and "/listens" not in path:
                return r  # no data for this user/range
            r.raise_for_status()
            remaining = r.headers.get("X-RateLimit-Remaining")
            if remaining is not None and remaining.isdigit() and int(remaining) <= 1:
                self.sleep(_reset_in(r, default=1.0) + 0.5)
            return r
        raise RuntimeError(f"ListenBrainz kept rate limiting {path}; try again later")

    def similar_users(self, user: str) -> list[dict]:
        """[{user_name, similarity}], best first."""
        r = self._get(f"/1/user/{user}/similar-users")
        if r.status_code != 200:
            return []
        data = r.json()
        rows = data.get("payload", data) if isinstance(data, dict) else data
        return sorted(rows or [], key=lambda u: -float(u.get("similarity") or 0))

    def top_recordings(self, user: str, range_: str, count: int = 10) -> list[dict]:
        r = self._get(f"/1/stats/user/{user}/recordings", {"range": range_, "count": count})
        if r.status_code != 200:
            return []
        return ((r.json().get("payload") or {}).get("recordings")) or []

    def recording_popularity(self, mbids: list[str]) -> list[dict]:
        r = self._request("POST", "/1/popularity/recording", json={"recording_mbids": mbids})
        return [x for x in r.json() if isinstance(x, dict)]

    def listens(self, user: str, max_ts: int | None = None, count: int = 100) -> list[dict]:
        params = {"count": count}
        if max_ts is not None:
            params["max_ts"] = max_ts
        r = self._get(f"/1/user/{user}/listens", params)
        return (r.json().get("payload") or {}).get("listens") or []


def _reset_in(r: httpx.Response, default: float) -> float:
    try:
        return max(0.0, float(r.headers.get("X-RateLimit-Reset-In", default)))
    except ValueError:
        return default


@dataclass
class SyncResult:
    fetched: int = 0
    inserted: int = 0
    pages: int = 0
    backfill_done: bool = False


def sync(
    store: Store,
    client: LBClient,
    user: str,
    classifier: OriginClassifier,
    page_size: int = 100,
    progress: Callable[[SyncResult, int], None] | None = None,
) -> SyncResult:
    res = SyncResult()

    def page(max_ts: int | None) -> tuple[list[dict], int | None, int | None]:
        listens = client.listens(user, max_ts=max_ts, count=page_size)
        res.pages += 1
        res.fetched += len(listens)
        rows = [r for r in (parse_listen(o, "lb_api", classifier) for o in listens) if r]
        res.inserted += store.insert(rows)
        tss = [int(o["listened_at"]) for o in listens if isinstance(o.get("listened_at"), (int, float))]
        if progress and tss:
            progress(res, min(tss))
        return listens, (min(tss) if tss else None), (max(tss) if tss else None)

    def next_cursor(oldest: int, prev: int | None) -> int:
        # max_ts is exclusive. Using oldest+1 re-reads listens sharing that second (ids dedupe them)
        # so none are lost at a page edge; fall back to `oldest` if we'd make no progress.
        return oldest if prev is not None and oldest + 1 >= prev else oldest + 1

    newest = store.get_state("lb_api.newest")
    newest = int(newest) if newest else None

    # 1) Catch up from now down to what we already have.
    if newest is not None:
        cursor, top = None, newest
        while True:
            listens, oldest, hi = page(cursor)
            if hi is not None:
                top = max(top, hi)
            if not listens or oldest is None or oldest <= newest:
                break
            cursor = next_cursor(oldest, cursor)
        store.set_state("lb_api.newest", top)

    # 2) Backfill (or resume it) down to the beginning of history.
    if store.get_state("lb_api.backfill_done") != "1":
        c = store.get_state("lb_api.backfill_cursor")
        cursor = int(c) if c else None
        while True:
            listens, oldest, hi = page(cursor)
            if newest is None and hi is not None:
                newest = hi
                store.set_state("lb_api.newest", hi)
            if not listens or oldest is None:
                break
            new_cursor = next_cursor(oldest, cursor)
            if cursor is not None and new_cursor >= cursor:
                break  # no progress: a whole page shares one second
            cursor = new_cursor
            store.set_state("lb_api.backfill_cursor", cursor)
        store.set_state("lb_api.backfill_done", "1")
        res.backfill_done = True
    return res
