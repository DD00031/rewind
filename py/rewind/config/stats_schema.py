"""The stats.json contract between Python and the web/video side.

The JSON Schema is generated from these models (`rewind schema`) and the TypeScript types are
generated from that schema. Do not hand-write the types on the TS side.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, PrivateAttr

SCHEMA_VERSION = 1


class ClipInfo(BaseModel):
    """Beat grid of one audio clip, keyed in Stats.clips by its media path."""

    bpm: float
    beats: list[float]  # seconds from the start of the clip
    duration: float  # seconds


class TrackRef(BaseModel):
    track: str
    artist: str
    album: str | None = None
    recording_mbid: str | None = None
    release_mbid: str | None = None
    plays: int
    minutes: float
    cover: str | None = None  # path relative to the stats.json folder
    palette: list[str] | None = None  # dominant cover colours, hex
    clip: str | None = None  # audio clip, relative path


class ArtistRef(BaseModel):
    artist: str
    plays: int
    minutes: float
    cover: str | None = None  # cover of their most played album
    image: str | None = None  # a photo of the artist, when enrich found one (Navidrome or Wikidata)
    palette: list[str] | None = None


class AlbumRef(BaseModel):
    album: str
    artist: str
    release_mbid: str | None = None
    plays: int
    minutes: float
    cover: str | None = None
    palette: list[str] | None = None


class GenreRef(BaseModel):
    genre: str
    plays: int
    minutes: float


class Meta(BaseModel):
    schema_version: int = SCHEMA_VERSION
    label: str
    year: int | None = None
    range_from: date
    range_to: date  # inclusive
    timezone: str
    generated_at: datetime
    history_from: date | None = None
    listens: int
    duplicates_excluded: int
    estimated_duration_share: float  # share of listens whose duration was the configured average


class DayStat(BaseModel):
    date: date
    plays: int
    minutes: float


class Totals(BaseModel):
    plays: int
    minutes: float
    unique_tracks: int
    unique_artists: int
    unique_albums: int
    days_with_music: int
    days_in_range: int
    top_day: DayStat | None = None


class Tops(BaseModel):
    tracks: list[TrackRef]
    artists: list[ArtistRef]
    albums: list[AlbumRef]
    genres: list[GenreRef] | None = None  # needs enrichment
    genre_count: int | None = None  # different genres played (genres is only the top N)


class TimedTrack(BaseModel):
    track: TrackRef
    at: datetime  # local time in the configured timezone


class Firsts(BaseModel):
    first_listen: TimedTrack | None = None
    top_track_first_listen: TimedTrack | None = None


class Series(BaseModel):
    label: str
    values: list[int]


class Journey(BaseModel):
    months: list[str]  # YYYY-MM
    top_track: TrackRef | None = None
    top_track_plays: list[int]
    top_artists: list[Series]


class Session(BaseModel):
    start: datetime
    end: datetime
    plays: int
    minutes: float


class Habits(BaseModel):
    heatmap: list[list[int]]  # [weekday 0=Mon][hour 0-23] plays, local time
    peak_hour: int
    peak_weekday: int
    chronotype: Literal["night_owl", "early_bird", "daytime", "evening"]
    night_share: float  # 22:00-04:59
    morning_share: float  # 05:00-09:59
    weekday_avg_plays: float  # per weekday in range
    weekend_avg_plays: float
    longest_session: Session | None = None


class Streak(BaseModel):
    artist: str
    days: int
    start: date
    end: date


class Loyalty(BaseModel):
    repeat_ratio: float  # 1 - unique tracks / plays
    top5_artist_share: float
    album_completion: float | None = None  # needs tracklists (enrichment)
    artist_streaks: list[Streak]


class Discovery(BaseModel):
    reliable: bool  # false when there is too little history before the range
    new_artists: int
    new_artist_share_of_artists: float
    new_artist_share_of_plays: float
    biggest: ArtistRef | None = None
    top_new: list[ArtistRef]


class DecadeShare(BaseModel):
    decade: str  # "1990s"
    plays: int
    share: float


class ListeningAge(BaseModel):
    weighted_release_year: float  # median release year of what you played, weighted by plays
    age: int  # Wrapped-style: you listen like someone who was 18 in that year
    top_decade: str
    decades: list[DecadeShare]
    coverage: float  # share of plays with a known release year


class OriginMonth(BaseModel):
    month: str
    spotify: int
    navidrome: int
    other: int


class OriginSplit(BaseModel):
    totals: dict[str, int]
    months: list[OriginMonth]


class PeriodTop(BaseModel):
    period: str
    plays: int
    track: TrackRef | None = None
    artist: ArtistRef | None = None


class Seasons(BaseModel):
    seasons: list[PeriodTop]
    months: list[PeriodTop]


class YearTops(BaseModel):
    year: int
    plays: int
    tracks: list[TrackRef]
    artists: list[ArtistRef]


class LostTrack(BaseModel):
    track: TrackRef  # plays/minutes = plays before the last 12 months
    last_played: date


class TimeCapsule(BaseModel):
    from_year: int
    season_tops: list[PeriodTop]
    quarter_tops: list[PeriodTop] = []
    years: list[YearTops]
    lost_and_found: list[LostTrack]
    ride_or_die_tracks: list[TrackRef]
    ride_or_die_artists: list[ArtistRef]
    then: YearTops | None = None
    now: YearTops | None = None


SoundStatusId = Literal["explorer", "devotee", "night_owl", "early_bird", "marathoner", "shapeshifter"]


class SoundStatus(BaseModel):
    status: SoundStatusId
    title: str
    text: str
    scores: dict[str, float]


class TwinTrack(BaseModel):
    track: str
    artist: str
    plays: int  # the twin's plays


class AudioTwin(BaseModel):
    user_name: str  # a public ListenBrainz user
    similarity: float  # 0..1 as reported by ListenBrainz
    top_track: TwinTrack | None = None
    shared_artists: list[str]  # artists in both your top lists


class ObscurePick(BaseModel):
    track: TrackRef
    listeners: int  # ListenBrainz users who ever played it
    global_plays: int


class Era(BaseModel):
    name: str
    name_source: Literal["template", "llm"] = "template"
    start: date
    end: date
    plays: int
    genre: str | None = None
    artists: list[str]
    track: TrackRef | None = None


class Book(BaseModel):
    title: str
    subtitle: str
    chapters: list[str]
    source: Literal["template", "llm"] = "template"


class MoodMonth(BaseModel):
    month: str  # YYYY-MM
    energy: float  # 0..1
    valence: float  # 0..1, sad -> happy
    bpm: float
    coverage: float  # share of that month's plays with audio features


class MoodEnergy(BaseModel):
    engine: str  # what measured it: numpy | clap
    months: list[MoodMonth]
    energy: float  # year average, play-weighted
    valence: float
    bpm: float
    coverage: float
    peak_energy_month: str
    calmest_month: str
    happiest_month: str
    most_energetic: TrackRef | None = None
    calmest: TrackRef | None = None


class Voice(BaseModel):
    src: str  # media path of the narration WAV
    duration: float  # seconds
    text: str


class AIResults(BaseModel):
    """What `rewind ai` added. Only present when it ran for these exact stats."""

    model: str | None = None  # the LLM that wrote the text
    captions: dict[str, str] = {}  # slide id -> narrator line
    voice: dict[str, Voice] = {}  # slide id -> narration audio
    art: dict[str, str] = {}  # artist name (or "background") -> media path of generated art
    art_engine: str | None = None


class Stats(BaseModel):
    _media: list = PrivateAttr(default_factory=list)
    meta: Meta
    totals: Totals | None = None
    tops: Tops | None = None
    firsts: Firsts | None = None
    journey: Journey | None = None
    habits: Habits | None = None
    loyalty: Loyalty | None = None
    discovery: Discovery | None = None
    listening_age: ListeningAge | None = None
    origin_split: OriginSplit | None = None
    seasons: Seasons | None = None
    time_capsule: TimeCapsule | None = None
    sound_status: SoundStatus | None = None
    eras: list[Era] | None = None
    book: Book | None = None
    audio_twin: AudioTwin | None = None
    obscure_picks: list[ObscurePick] | None = None
    mood_energy: MoodEnergy | None = None
    ai: AIResults | None = None
    palette: list[str] | None = None  # year palette from the top album covers
    clips: dict[str, ClipInfo] = {}  # media path of each clip used above -> its beats
    skipped: dict[str, str] = {}  # family -> reason
    warnings: list[str] = []


def _tidy(node):
    """Drop per-property titles (they become noisy TS type aliases) and close objects."""
    if isinstance(node, dict):
        if "properties" in node:
            for prop in node["properties"].values():
                if isinstance(prop, dict):
                    prop.pop("title", None)
            node.setdefault("additionalProperties", False)
        for v in node.values():
            _tidy(v)
    elif isinstance(node, list):
        for v in node:
            _tidy(v)
    return node


def json_schema() -> dict:
    schema = _tidy(Stats.model_json_schema())
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "Stats"
    return schema
