import json
import zipfile
from datetime import date

import httpx
import pytest

from rewind.ingest.listenbrainz_api import LBClient, sync
from rewind.ingest.listenbrainz_export import ExportFormatError, iter_export
from rewind.ingest.parse import parse_listen
from rewind.synthetic import generate, write_export_zip

from conftest import listen


def ingest_zip(store, classifier, path):
    return sum(store.insert(b) for b in iter_export(path, classifier))


def test_export_jsonl_layout(tmp_path, store, classifier):
    listens = list(generate(date(2025, 1, 1), date(2025, 2, 15), per_day=10))
    path = write_export_zip(tmp_path / "export.zip", listens)
    n = ingest_zip(store, classifier, path)
    assert n == len({parse_listen(l, "x", classifier).id for l in listens})
    # Re-importing the same export adds nothing.
    assert ingest_zip(store, classifier, path) == 0


def test_export_json_array_and_iso_timestamps(tmp_path, store, classifier):
    path = tmp_path / "old.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("user.json", "{}")
        zf.writestr("listens.json", json.dumps([
            listen(1_700_000_000, track="A"),
            {**listen(0, track="B"), "listened_at": "2023-11-14T22:13:20Z"},
        ], indent=2))
    assert ingest_zip(store, classifier, path) == 2


def test_export_pretty_printed_object(tmp_path, store, classifier):
    path = tmp_path / "obj.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("listens/all.json", json.dumps({"payload": {"listens": [listen(1_700_000_000)]}}, indent=2))
    assert ingest_zip(store, classifier, path) == 1


def test_export_unrecognized_lists_files(tmp_path, store, classifier):
    path = tmp_path / "bad.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("user.json", "{}")
        zf.writestr("notes.txt", "hi")
    with pytest.raises(ExportFormatError) as e:
        ingest_zip(store, classifier, path)
    assert "notes.txt" in str(e.value) and "user.json" in str(e.value)


class FakeLB:
    """Serves listens newest-first with exclusive max_ts, like the real endpoint."""

    def __init__(self, listens, remaining="50"):
        self.listens = sorted(listens, key=lambda l: -l["listened_at"])
        self.calls = []
        self.remaining = remaining

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Token secret"
        assert request.headers["User-Agent"].startswith("rewind/")
        q = dict(request.url.params)
        self.calls.append(q)
        max_ts = int(q["max_ts"]) if "max_ts" in q else None
        page = [l for l in self.listens if max_ts is None or l["listened_at"] < max_ts][: int(q["count"])]
        return httpx.Response(200, json={"payload": {"count": len(page), "listens": page}},
                              headers={"X-RateLimit-Remaining": self.remaining, "X-RateLimit-Reset-In": "3"})


def make_client(fake, sleeps):
    return LBClient("https://lb.test", "secret", http=httpx.Client(transport=httpx.MockTransport(fake)),
                    sleep=sleeps.append, clock=lambda: 1e9, min_interval=0)


def test_api_backfill_then_incremental(store, classifier):
    listens = [listen(1_000_000 + i * 60, track=f"T{i}") for i in range(250)]
    # Two listens in the same second straddling a page edge must both arrive.
    listens.append(listen(1_000_000 + 150 * 60, track="same-second"))
    fake, sleeps = FakeLB(listens), []
    res = sync(store, make_client(fake, sleeps), "me", classifier, page_size=100)
    assert res.backfill_done and store.count() == 251

    fake.listens = sorted(fake.listens + [listen(2_000_000 + i, track=f"new{i}") for i in range(5)],
                          key=lambda l: -l["listened_at"])
    calls_before = len(fake.calls)
    res = sync(store, make_client(fake, sleeps), "me", classifier, page_size=100)
    assert res.inserted == 5 and store.count() == 256
    assert len(fake.calls) - calls_before == 1  # one page reached already-stored listens


def test_api_respects_rate_limit_headers(store, classifier):
    fake, sleeps = FakeLB([listen(1_000_000, track="x")], remaining="0"), []
    sync(store, make_client(fake, sleeps), "me", classifier)
    assert sleeps and all(s >= 3 for s in sleeps)


def test_api_retries_429(store, classifier):
    sleeps, state = [], {"n": 0}

    def handler(request):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(429, headers={"X-RateLimit-Reset-In": "2"})
        return httpx.Response(200, json={"payload": {"listens": []}})

    client = LBClient("https://lb.test", "secret", http=httpx.Client(transport=httpx.MockTransport(handler)),
                      sleep=sleeps.append, clock=lambda: 0, min_interval=0)
    assert client.listens("me") == []
    assert sleeps == [2.5]
