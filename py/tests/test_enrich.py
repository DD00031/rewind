import hashlib
import io
import shutil
import subprocess
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from PIL import Image

from rewind.enrich.coverart import enrich_covers
from rewind.enrich.http import PoliteClient
from rewind.enrich.match import clean_title, match_tracks
from rewind.enrich.musicbrainz import MusicBrainz, enrich_musicbrainz
from rewind.enrich.navidrome import Subsonic, SubsonicError, sync_library
from rewind.ingest.parse import parse_listen
from rewind.media.clips import cut_clip
from rewind.media.palette import extract_palette

from conftest import listen

REC = "11111111-1111-1111-1111-111111111111"
ART = "22222222-2222-2222-2222-222222222222"
REL = "33333333-3333-3333-3333-333333333333"


def jpeg(color=(200, 30, 30)) -> bytes:
    buf = io.BytesIO()
    im = Image.new("RGB", (100, 100), color)
    im.paste((20, 20, 200), (0, 0, 50, 100))
    im.save(buf, "JPEG")
    return buf.getvalue()


def mb_listen(ts, **kw):
    l = listen(ts, artist="Artist", track="Song", album="Album", **kw)
    l["track_metadata"]["mbid_mapping"] = {"recording_mbid": REC, "artist_mbids": [ART], "release_mbid": REL}
    return l


def test_musicbrainz_lookup_and_disk_cache(tmp_path, store, classifier):
    store.insert([parse_listen(mb_listen(1000), "lb_export", classifier)])
    calls = []

    def handler(req: httpx.Request):
        calls.append(req.url.path)
        assert req.headers["User-Agent"].startswith("rewind/")
        assert req.url.params["fmt"] == "json"
        if "/recording/" in req.url.path:
            return httpx.Response(200, json={"id": REC, "length": 201000, "first-release-date": "1997-05-21",
                                             "genres": [{"name": "rock", "count": 1}, {"name": "alternative rock", "count": 5}],
                                             "artist-credit": [{"artist": {"id": ART, "name": "Artist"}}]})
        return httpx.Response(200, json={"id": ART, "name": "Artist", "country": "GB", "genres": []})

    client = PoliteClient(0, http=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)
    mb = MusicBrainz(tmp_path / "mb", client)
    assert enrich_musicbrainz(store, mb) == {"recordings": 1, "artists": 1}
    row = store.con.execute("SELECT length_ms, first_release_year, genres FROM mb_recordings").fetchall()[0]
    assert row == (201000, 1997, ["alternative rock", "rock"])
    assert store.con.execute("SELECT country FROM mb_artists").fetchall()[0][0] == "GB"
    # Second run: nothing left to do, and the disk cache answers without network.
    assert enrich_musicbrainz(store, mb) == {"recordings": 0, "artists": 0}
    store.con.execute("DELETE FROM mb_recordings")
    enrich_musicbrainz(store, mb)
    assert len(calls) == 2


def test_musicbrainz_404_is_cached(tmp_path):
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        return httpx.Response(404, json={"error": "Not Found"})

    mb = MusicBrainz(tmp_path, PoliteClient(0, http=httpx.Client(transport=httpx.MockTransport(handler))))
    assert mb.recording(REC) == {"_status": "not_found"}
    mb.recording(REC)
    assert n["calls"] == 1


def test_polite_client_spaces_requests_and_retries_503():
    sleeps, t = [], {"now": 0.0}
    responses = iter([httpx.Response(503, headers={"Retry-After": "3"}), httpx.Response(200), httpx.Response(200)])
    client = PoliteClient(1.0, http=httpx.Client(transport=httpx.MockTransport(lambda r: next(responses))),
                          sleep=lambda s: (sleeps.append(s), t.__setitem__("now", t["now"] + s)), clock=lambda: t["now"])
    assert client.get("https://x.test/a").status_code == 200
    client.get("https://x.test/b")
    assert sleeps == [3, 1]  # retry-after (which also covers the spacing), then 1 s before the next request


class FakeNavidrome:
    PASSWORD = "pw"

    def __init__(self, songs):
        self.songs = songs

    def __call__(self, req: httpx.Request):
        q = {k: v[0] for k, v in parse_qs(urlparse(str(req.url)).query, keep_blank_values=True).items()}
        if hashlib.md5((self.PASSWORD + q["s"]).encode()).hexdigest() != q["t"]:
            return httpx.Response(200, json={"subsonic-response": {"status": "failed", "error": {"code": 40, "message": "Wrong username or password"}}})
        endpoint = req.url.path.rsplit("/", 1)[-1]
        if endpoint == "search3":
            off, cnt = int(q["songOffset"]), int(q["songCount"])
            return httpx.Response(200, json={"subsonic-response": {"status": "ok", "searchResult3": {"song": self.songs[off:off + cnt]}}})
        if endpoint == "getCoverArt":
            return httpx.Response(200, content=jpeg((10, 200, 10)), headers={"content-type": "image/jpeg"})
        return httpx.Response(200, json={"subsonic-response": {"status": "ok"}})


def nd_song(i, title, artist="Artist", album="Album", mbid=None):
    return {"id": f"s{i}", "title": title, "artist": artist, "album": album, "albumId": "al1", "duration": 200,
            "path": f"{artist}/{album}/{i:02d}.flac", "musicBrainzId": mbid, "coverArt": "al-al1", "year": 2001,
            "genre": "Rock", "suffix": "flac"}


def test_subsonic_auth_paging_and_matching(store, classifier):
    songs = [nd_song(i, f"Filler {i}") for i in range(7)] + [
        nd_song(10, "Song", mbid=REC),
        nd_song(11, "Exact Title"),
        nd_song(12, "Remastered Thing"),
        nd_song(13, "Fuzzy Tittle"),
    ]
    fake = FakeNavidrome(songs)
    nd = Subsonic("http://nd.test", "me", "pw", http=httpx.Client(transport=httpx.MockTransport(fake)))
    assert len(list(nd.iter_songs(page=4))) == len(songs)
    with pytest.raises(SubsonicError, match="Wrong username"):
        Subsonic("http://nd.test", "me", "bad", http=httpx.Client(transport=httpx.MockTransport(fake))).ping()

    store.insert([parse_listen(l, "lb_export", classifier) for l in [
        mb_listen(1),
        listen(2, artist="Artist", track="exact title", album="Album"),
        listen(3, artist="Artist", track="Remastered Thing - 2011 Remaster", album="Album"),
        listen(4, artist="Artist", track="Fuzzy Title", album="Album"),
        listen(5, artist="Nobody", track="Unknown"),
    ]])
    assert sync_library(store, nd) == len(songs)
    counts = match_tracks(store)
    assert counts == {"mbid": 1, "exact": 1, "normalized": 1, "fuzzy": 1, "none": 1}
    got = dict(store.con.execute("SELECT split_part(track_key, chr(31), 2), nd_song_id FROM track_matches").fetchall())
    assert got["song"] == "s10" and got["fuzzy title"] == "s13" and got["unknown"] is None


def test_clean_title():
    assert clean_title("Song (2011 Remaster)") == "song"
    assert clean_title("Song - Live at Wembley") == "song"
    assert clean_title("Song (feat. Someone)") == "song"
    assert clean_title("(Untitled)") == "(untitled)"


def test_covers_caa_then_navidrome_fallback(tmp_path, store, classifier):
    store.insert([parse_listen(l, "lb_export", classifier) for l in [
        mb_listen(1), listen(2, artist="Other", track="x", album="No MBID")]])
    nd = Subsonic("http://nd.test", "me", "pw", http=httpx.Client(transport=httpx.MockTransport(
        FakeNavidrome([nd_song(1, "x", artist="Other", album="No MBID")]))))
    sync_library(store, nd)
    match_tracks(store)
    caa = PoliteClient(0, http=httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, content=jpeg(), headers={"content-type": "image/jpeg"})
        if REL in str(r.url) else httpx.Response(404))))
    got = enrich_covers(store, tmp_path / "covers", caa, nd)
    assert got == {"caa": 1, "navidrome": 1, "none": 0}
    palettes = [p for (p,) in store.con.execute("SELECT palette FROM covers ORDER BY source").fetchall()]
    assert all(2 <= len(p) <= 5 for p in palettes)


def test_palette_finds_both_colours(tmp_path):
    p = tmp_path / "c.jpg"
    p.write_bytes(jpeg((200, 30, 30)))
    pal = extract_palette(p)
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in pal[:2]]
    assert any(r > 150 and b < 80 for r, g, b in rgb) and any(b > 150 and r < 80 for r, g, b in rgb)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_cut_clip(tmp_path):
    src = tmp_path / "song.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=90", str(src)], check=True)
    start = cut_clip(src, tmp_path / "clip.m4a", 90_000, clip_ms=10_000)
    assert start == int(90_000 * 0.35)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(tmp_path / "clip.m4a")], capture_output=True, text=True, check=True).stdout
    assert 9.5 < float(out) < 10.5
