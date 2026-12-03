"""Deterministic synthetic ListenBrainz history for tests, CI and `rewind demo`.

All artists, albums and tracks are made up. The `additional_info` fields imitate the shapes the real
importers/scrobblers send (Spotify importer, live Spotify, Navidrome, Last.fm import), so origin
classification and dedup get exercised. ~3% of listens are submitted twice from a second source.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import uuid
import zipfile
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ADJ = ["Velvet", "Paper", "Static", "Golden", "Hollow", "Neon", "Quiet", "Silver", "Wild", "Lunar",
       "Copper", "Glass", "Northern", "Saint", "Cobalt", "Ivory", "Feral", "Midnight", "Electric", "Sleepy"]
NOUN = ["Harbor", "Engines", "Lanterns", "Orchard", "Tides", "Satellites", "Foxes", "Cathedral", "Rivers",
        "Machines", "Gardens", "Signals", "Pilots", "Comets", "Choir", "Arcade", "Wolves", "Monsoon", "Atlas", "Parade"]
WORDS = ["Light", "Fever", "Echo", "Summer", "Run", "Ghost", "Home", "Heart", "Drive", "Bloom", "Rain", "Stay",
         "Gravity", "Weekend", "Ocean", "Fire", "Holiday", "Mirror", "Dust", "Signal", "Paradise", "Forever"]
# Relative listening by local hour, evening-heavy with a late tail.
HOUR_W = [3, 2, 1, .5, .3, .3, .8, 2, 4, 5, 5, 5, 6, 5, 5, 5, 6, 7, 8, 8, 9, 9, 7, 5]


def _mbid(*parts: str) -> str:
    return str(uuid.UUID(hashlib.md5("|".join(parts).encode()).hexdigest()))


def _catalog(rng: random.Random, n_artists: int = 60):
    names = rng.sample([f"{a} {b}" for a in ADJ for b in NOUN], n_artists)
    catalog = []
    for i, artist in enumerate(names):
        albums = []
        for a in range(rng.randint(1, 3)):
            title = f"{rng.choice(WORDS)} {rng.choice(WORDS)}" if a else rng.choice(WORDS)
            tracks = []
            for t in range(rng.randint(6, 12)):
                tname = rng.choice(WORDS) if rng.random() < .5 else f"{rng.choice(WORDS)} {rng.choice(WORDS)}"
                if any(x[0] == tname for x in tracks):
                    tname = f"{tname} ({t + 1})"
                tracks.append((tname, rng.randint(150, 330) * 1000))
            albums.append((title, tracks))
        catalog.append({"artist": artist, "albums": albums, "debut": None, "retire": None, "idx": i})
    return catalog


def generate(start: date, end: date, seed: int = 7, per_day: float = 25, tz: str = "Europe/Amsterdam") -> Iterator[dict]:
    rng = random.Random(seed)
    zone = ZoneInfo(tz)
    cat = _catalog(rng)
    span = (end - start).days or 1
    for a in cat:
        r = rng.random()
        if r < .3:  # discovered later
            a["debut"] = start + timedelta(days=rng.randint(span // 4, span))
        elif r < .4:  # dropped off: lost & found material
            a["retire"] = start + timedelta(days=rng.randint(span // 5, span // 2))
    base_w = [1 / (i + 1) ** .9 for i in range(len(cat))]
    d = start
    while d <= end:
        # Slowly drifting favourites so yearly tops change.
        drift = (d - start).days / 365
        weights = [w * (1.5 + math.sin(drift * 2 + a["idx"])) for w, a in zip(base_w, cat)]
        weights = [0 if (a["debut"] and d < a["debut"]) or (a["retire"] and d > a["retire"]) else
                   w * (4 if a["debut"] and (d - a["debut"]).days < 60 else 1) for w, a in zip(weights, cat)]
        n = max(0, int(rng.gauss(per_day * (1.3 if d.weekday() >= 5 else 1), per_day / 3)))
        hours = sorted(rng.choices(range(24), HOUR_W, k=n))
        prev_end = None
        for h in hours:
            a = rng.choices(cat, weights)[0]
            album, tracks = rng.choice(a["albums"])
            track, dur = tracks[min(int(rng.expovariate(.35)), len(tracks) - 1)]
            local = datetime.combine(d, time(h, rng.randint(0, 59), rng.randint(0, 59)), zone)
            if prev_end and local < prev_end:
                local = prev_end
            prev_end = local + timedelta(milliseconds=dur)
            ts = int(local.astimezone(UTC).timestamp())
            origin = _origin(rng, d)
            yield _listen(ts, a["artist"], track, album, dur, origin, rng)
            if rng.random() < .03:  # same play scrobbled twice by different sources
                other = "spotify_live" if origin == "spotify_import" else "spotify_import"
                yield _listen(ts + rng.randint(-12, 12), a["artist"], track, album, dur, other, rng)
        d += timedelta(days=1)


def _origin(rng: random.Random, d: date) -> str:
    if d < date(2024, 3, 1):
        return "spotify_import" if rng.random() < .85 else "lastfm"
    r = rng.random()
    return "spotify_live" if r < .5 else "navidrome" if r < .92 else "lastfm"


def _listen(ts: int, artist: str, track: str, album: str, dur: int, origin: str, rng: random.Random) -> dict:
    ai: dict = {}
    if origin == "spotify_import":
        ai = {"music_service": "spotify.com", "submission_client": "ListenBrainz Archive Importer",
              "spotify_id": f"https://open.spotify.com/track/{_mbid(artist, track)[:22]}", "duration_ms": dur}
    elif origin == "spotify_live":
        ai = {"music_service": "spotify.com", "submission_client": "listenbrainz", "duration_ms": dur,
              "origin_url": f"https://open.spotify.com/track/{_mbid(artist, track)[:22]}"}
    elif origin == "navidrome":
        ai = {"submission_client": "Navidrome", "submission_client_version": "0.53.3", "duration": dur // 1000}
    else:
        ai = {"submission_client": "Last.fm Import"}
    tm = {"artist_name": artist, "track_name": track, "release_name": album, "additional_info": ai}
    if rng.random() < .7:
        tm["mbid_mapping"] = {"recording_mbid": _mbid("rec", artist, track), "release_mbid": _mbid("rel", artist, album),
                              "artist_mbids": [_mbid("art", artist)], "recording_name": track}
    return {"listened_at": ts, "inserted_at": ts + 5, "recording_msid": _mbid("msid", str(ts), track),
            "track_metadata": tm}


def write_export_zip(path: Path, listens: list[dict] | Iterator[dict], user: str = "demo") -> Path:
    """Write the documented export layout: user.json + listens/<year>/<month>.jsonl."""
    by_month: dict[tuple[int, int], list[dict]] = {}
    for l in listens:
        dt = datetime.fromtimestamp(l["listened_at"], UTC)
        by_month.setdefault((dt.year, dt.month), []).append(l)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("user.json", json.dumps({"user_id": 1, "username": user}))
        for (y, m), ls in sorted(by_month.items()):
            ls.sort(key=lambda l: l["listened_at"], reverse=True)
            zf.writestr(f"listens/{y}/{m}.jsonl", "\n".join(json.dumps(l) for l in ls) + "\n")
    return path


GENRES = ["indie rock", "synth-pop", "dream pop", "electronic", "folk", "hip hop", "post-punk", "jazz",
          "ambient", "soul", "shoegaze", "house"]


def fake_enrichment(store, cfg, seed: int = 7, clips: bool = True) -> dict[str, int]:
    """Fill the enrichment tables as if MusicBrainz and a Navidrome library existed, so the demo shows
    genres, release years, covers and clips. Covers are generated art; clips are synthesized tones."""
    from PIL import Image, ImageDraw, ImageFilter

    from rewind.enrich.artists import artist_image_name
    from rewind.enrich.coverart import cover_name
    from rewind.enrich.match import match_tracks
    from rewind.ingest.parse import normalize, primary_artist
    from rewind.media.clips import clip_name, ffmpeg_path, wanted_tracks
    from rewind.media.palette import extract_palette

    rng = random.Random(seed)
    cat = _catalog(rng)
    meta_rng = random.Random(seed + 1)
    con = store.con
    recs, artists, songs, covers = [], [], [], []
    covers_dir = cfg.media_dir / "covers"
    covers_dir.mkdir(parents=True, exist_ok=True)
    for a in cat:
        artist = a["artist"]
        genre = meta_rng.choice(GENRES)
        artists.append((_mbid("art", artist), "ok", artist, meta_rng.choice(["NL", "GB", "US", "SE", "DE"]), [genre]))
        base_year = meta_rng.choice([1972, 1985, 1994, 2003, 2011, 2016, 2019, 2021, 2023, 2024])
        for ai, (album, tracks) in enumerate(a["albums"]):
            year = min(2026, base_year + ai * meta_rng.randint(1, 4))
            album_id = _mbid("album", artist, album)
            for n, (track, dur) in enumerate(tracks, 1):
                rec = _mbid("rec", artist, track)
                recs.append((rec, "ok", dur, year, [genre], [_mbid("art", artist)]))
                songs.append((_mbid("song", artist, album, track), track, artist, album, album_id, dur,
                              f"{artist}/{album}/{n:02d} {track}.flac", rec if n % 3 else None, album_id, year,
                              genre.title(), "flac"))
            rkey = f"{normalize(primary_artist(artist))}\x1f{normalize(album)}"
            path = covers_dir / cover_name(rkey)
            _cover_art(path, meta_rng, Image, ImageDraw, ImageFilter)
            covers.append((rkey, path.name, "demo", extract_palette(path)))
    con.executemany("INSERT OR REPLACE INTO mb_recordings VALUES (?, ?, ?, ?, ?, ?)", recs)
    con.executemany("INSERT OR REPLACE INTO mb_artists VALUES (?, ?, ?, ?, ?)", artists)
    con.execute("DELETE FROM nd_songs")
    con.executemany("INSERT OR REPLACE INTO nd_songs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", songs)
    con.executemany("INSERT OR REPLACE INTO covers VALUES (?, ?, ?, ?)", covers)
    portraits, art_dir = [], cfg.media_dir / "artists"
    art_dir.mkdir(parents=True, exist_ok=True)
    for a in cat:
        key = normalize(primary_artist(a["artist"]))
        path = art_dir / artist_image_name(key)
        _portrait(path, meta_rng, Image, ImageDraw, ImageFilter)
        portraits.append((key, path.name, "demo", extract_palette(path)))
    con.executemany("INSERT OR REPLACE INTO artist_images VALUES (?, ?, ?, ?)", portraits)
    matches = match_tracks(store)

    # ListenBrainz community data: a made-up similar user and global popularity.
    from rewind.enrich.listenbrainz_social import set_cache, twin_key

    set_cache(store, "similar_users", [{"user_name": "quiet_fox_42", "similarity": 0.83},
                                       {"user_name": "tapedeck", "similarity": 0.61}])
    picks = meta_rng.sample([(a["artist"], t[0]) for a in cat for _, ts in a["albums"] for t in ts], 8)
    twin_recs = [{"track_name": t, "artist_name": ar, "listen_count": 90 - i * 9} for i, (ar, t) in enumerate(picks)]
    for range_ in ("this_year", "all_time"):
        set_cache(store, twin_key("quiet_fox_42", range_), twin_recs)
    set_cache(store, "twin_fetched_year", datetime.now().year)
    pop = []
    for rec, *_ in recs:
        users = int(meta_rng.lognormvariate(6, 1.6))
        pop.append((rec, users * meta_rng.randint(3, 30), users))
    con.executemany("INSERT OR REPLACE INTO lb_popularity VALUES (?, ?, ?)", pop)

    made = 0
    ff = ffmpeg_path()
    if ff and clips:
        import subprocess

        clips_dir = cfg.media_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        secs = cfg.navidrome.clip_seconds
        for tkey in wanted_tracks(store, cfg, per_year=10, all_time=20):
            dest = clips_dir / clip_name(tkey)
            if not dest.exists():
                h = int(hashlib.md5(tkey.encode()).hexdigest()[:6], 16)
                root = 110 * 2 ** ((h % 12) / 12)
                bpm = 90 + h % 50
                beat = 60 / bpm
                expr = (f"0.18*sin(2*PI*{root:.2f}*t)+0.12*sin(2*PI*{root * 1.25:.2f}*t)"
                        f"+0.1*sin(2*PI*{root * 1.5:.2f}*t)+0.35*sin(2*PI*55*t)*exp(-25*mod(t,{beat:.4f}))")
                subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i",
                                f"aevalsrc='{expr}':s=44100:d={secs}", "-ac", "2", "-c:a", "aac",
                                "-b:a", "128k", "-af", f"afade=t=in:d=1,afade=t=out:st={secs - 2}:d=2", str(dest)], check=True)
            con.execute("INSERT OR REPLACE INTO clips (track_key, path, start_ms, duration_ms) VALUES (?, ?, 0, ?)", [tkey, dest.name, secs * 1000])
            made += 1
        from rewind.media.beats import analyze_clips

        analyze_clips(store, clips_dir)

    # Audio features for every track, as if `rewind ai --only analysis` had run: each artist has a
    # characteristic energy/mood, tracks vary around it.
    feats = []
    for (tkey,) in con.execute("SELECT DISTINCT track_key FROM listens").fetchall():
        a = int(hashlib.md5(tkey.split("|")[0].encode()).hexdigest()[:6], 16)
        t = int(hashlib.md5(tkey.encode()).hexdigest()[:6], 16)
        energy = min(1, max(0, (a % 100) / 100 * 0.8 + (t % 40) / 100))
        valence = min(1, max(0, ((a // 100) % 100) / 100 * 0.7 + (t % 30) / 100))
        feats.append((tkey, "synthetic", 80 + (t % 80), round(energy, 3), round(valence, 3), 0.5,
                      "major" if t % 3 else "minor", None))
    con.executemany("INSERT OR REPLACE INTO audio_features (track_key, engine, bpm, energy, valence, brightness, mode, embedding) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", feats)
    return {"songs": len(songs), "covers": len(covers), "artists": len(portraits), "clips": made, **{f"match_{k}": v for k, v in matches.items()}}


def _cover_art(path: Path, rng: random.Random, Image, ImageDraw, ImageFilter) -> None:
    """Abstract generated cover: soft gradient blobs and a few lines."""
    size = 500
    hue = rng.random()
    import colorsys

    def col(dh, s, v):
        r, g, b = colorsys.hsv_to_rgb((hue + dh) % 1, s, v)
        return int(r * 255), int(g * 255), int(b * 255)

    im = Image.new("RGB", (size, size), col(0, .5, .2))
    d = ImageDraw.Draw(im)
    for _ in range(5):
        x, y, r = rng.randint(0, size), rng.randint(0, size), rng.randint(80, 260)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col(rng.choice([0, .08, .5, .6]), rng.uniform(.4, .9), rng.uniform(.5, 1)))
    im = im.filter(ImageFilter.GaussianBlur(40))
    d = ImageDraw.Draw(im)
    for i in range(rng.randint(3, 9)):
        y = rng.randint(0, size)
        d.line([(0, y), (size, y + rng.randint(-120, 120))], fill=col(.5, .2, .95), width=2)
    im.save(path, quality=88)


def _portrait(path: Path, rng: random.Random, Image, ImageDraw, ImageFilter) -> None:
    """Stand-in artist photo: a soft-lit silhouette (head and shoulders) on a coloured backdrop."""
    import colorsys

    size, hue = 600, rng.random()

    def col(dh, s, v):
        r, g, b = colorsys.hsv_to_rgb((hue + dh) % 1, s, v)
        return int(r * 255), int(g * 255), int(b * 255)

    im = Image.new("RGB", (size, size), col(0, .55, .55))
    d = ImageDraw.Draw(im)
    lx = rng.randint(80, size - 80)
    d.ellipse([lx - 260, -200, lx + 260, 320], fill=col(.06, .35, .95))  # key light
    im = im.filter(ImageFilter.GaussianBlur(70))
    d = ImageDraw.Draw(im)
    cx, dark = size // 2 + rng.randint(-40, 40), col(.5, .5, .14)
    d.ellipse([cx - 95, 150, cx + 95, 370], fill=dark)  # head
    d.rounded_rectangle([cx - 230, 390, cx + 230, size + 200], radius=150, fill=dark)  # shoulders
    d.rectangle([cx - 45, 340, cx + 45, 420], fill=dark)  # neck
    im.filter(ImageFilter.GaussianBlur(2)).save(path, quality=86)
