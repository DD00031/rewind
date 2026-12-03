"""Turn a ListenBrainz listen object (API or export) into a row for the store."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime

from rewind.store.origin import OriginClassifier

_WS = re.compile(r"\s+")
_FEAT = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", re.IGNORECASE)


def normalize(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s).casefold()
    return _WS.sub(" ", s).strip()


def primary_artist(artist: str) -> str:
    """'A feat. B' -> 'A'. Band names with '&' are left alone."""
    return _FEAT.sub("", artist).strip() or artist


def listen_id(ts: int, artist: str, track: str) -> str:
    return hashlib.sha1(f"{ts}|{normalize(artist)}|{normalize(track)}".encode()).hexdigest()[:24]


def parse_ts(v) -> int | None:
    """Unix seconds from int/float/numeric string/ISO 8601."""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        v = v.strip()
        if v.lstrip("-").isdigit():
            return int(v)
        try:
            dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return int(dt.timestamp())
    return None


@dataclass(slots=True)
class ListenRow:
    id: str
    listened_at: datetime  # naive UTC
    track_name: str
    artist_name: str
    release_name: str | None
    recording_mbid: str | None
    artist_mbids: list[str] | None
    release_mbid: str | None
    duration_ms: int | None
    origin: str
    submission_client: str | None
    music_service: str | None
    media_player: str | None
    ingest_source: str
    artist_key: str
    track_key: str
    release_key: str | None
    raw: str


COLUMNS = list(ListenRow.__dataclass_fields__)


def _str(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _duration_ms(ai: dict) -> int | None:
    for key, mult in (("duration_ms", 1), ("duration", 1000)):
        v = ai.get(key)
        try:
            if v is not None and float(v) > 0:
                return int(float(v) * mult)
        except (TypeError, ValueError):
            pass
    return None


def parse_listen(obj: dict, source: str, classifier: OriginClassifier) -> ListenRow | None:
    if not isinstance(obj, dict):
        return None
    tm = obj.get("track_metadata") or {}
    artist = _str(tm.get("artist_name"))
    track = _str(tm.get("track_name"))
    ts = parse_ts(obj.get("listened_at"))
    if not artist or not track or ts is None:
        return None
    ai = tm.get("additional_info") or {}
    mm = tm.get("mbid_mapping") or {}
    artist_mbids = mm.get("artist_mbids") or ai.get("artist_mbids") or None
    if artist_mbids is not None and not isinstance(artist_mbids, list):
        artist_mbids = None
    release = _str(tm.get("release_name"))
    return ListenRow(
        id=listen_id(ts, artist, track),
        listened_at=datetime.fromtimestamp(ts, UTC).replace(tzinfo=None),
        track_name=track,
        artist_name=artist,
        release_name=release,
        recording_mbid=_str(mm.get("recording_mbid") or ai.get("recording_mbid")),
        artist_mbids=[str(a) for a in artist_mbids] if artist_mbids else None,
        release_mbid=_str(mm.get("release_mbid") or ai.get("release_mbid")),
        duration_ms=_duration_ms(ai),
        origin=classifier.classify(ai),
        submission_client=_str(ai.get("submission_client")),
        music_service=_str(ai.get("music_service") or ai.get("music_service_name")),
        media_player=_str(ai.get("media_player")),
        ingest_source=source,
        artist_key=normalize(primary_artist(artist)),
        track_key=f"{normalize(primary_artist(artist))}\x1f{normalize(track)}",
        release_key=f"{normalize(primary_artist(artist))}\x1f{normalize(release)}" if release else None,
        raw=json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
    )
