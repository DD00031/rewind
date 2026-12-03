"""LLM-written text: era names, the year-as-book title, the sound-status blurb and slide captions.

The model only sees an aggregated digest of stats.json (never listen rows). Output is validated;
a caption that mentions a number the inputs don't contain is dropped in favour of its template.
"""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field

from rewind.ai.llm import LLM
from rewind.config.stats_schema import Stats

SYSTEM = (
    "You write the narration for a personal 'year in music' recap, like a friend who noticed how someone "
    "listened all year. Second person, warm, a little playful, concrete. No emojis, no hashtags, no exclamation "
    "marks in a row, no clichés like 'sonic journey' or 'soundtrack of your life'. Never mention Spotify. "
    "Use only the facts you are given and never invent numbers. Reply with JSON only."
)


def digest(s: Stats) -> dict:
    """Aggregated facts the LLM may use."""
    d: dict = {"year": s.meta.year or s.meta.label}
    if s.totals:
        d["minutes"] = round(s.totals.minutes)
        d["hours"] = round(s.totals.minutes / 60)
        d["plays"] = s.totals.plays
        d["days_with_music"] = s.totals.days_with_music
    if s.tops:
        d["top_artists"] = [{"artist": a.artist, "plays": a.plays} for a in s.tops.artists[:5]]
        d["top_tracks"] = [{"track": t.track, "artist": t.artist, "plays": t.plays} for t in s.tops.tracks[:5]]
        d["top_albums"] = [{"album": a.album, "artist": a.artist} for a in s.tops.albums[:3]]
        if s.tops.genres:
            d["top_genres"] = [g.genre for g in s.tops.genres[:5]]
    if s.listening_age:
        d["listening_age"] = {"age": s.listening_age.age, "sounds_like_year": s.listening_age.weighted_release_year,
                              "top_decade": s.listening_age.top_decade}
    if s.habits:
        d["habits"] = {"chronotype": s.habits.chronotype.replace("_", " "), "peak_hour": s.habits.peak_hour}
    if s.sound_status:
        d["sound_status"] = {"title": s.sound_status.title, "why": s.sound_status.text}
    if s.discovery and s.discovery.reliable:
        d["new_artists"] = s.discovery.new_artists
    if s.eras:
        d["eras"] = [{"from": e.start.isoformat(), "to": e.end.isoformat(), "genre": e.genre, "artists": e.artists[:3],
                      "track": e.track.track if e.track else None} for e in s.eras]
    if s.mood_energy:
        d["mood"] = {"most_energetic_month": s.mood_energy.peak_energy_month, "calmest_month": s.mood_energy.calmest_month,
                     "happiest_month": s.mood_energy.happiest_month}
    return d


class BookOut(BaseModel):
    title: str = Field(max_length=48)
    subtitle: str = Field(max_length=120)


class StoryOut(BaseModel):
    eras: list[str]
    book: BookOut
    sound_status: str = Field(max_length=260)


class CaptionItem(BaseModel):
    id: str
    text: str = Field(max_length=160)


class CaptionsOut(BaseModel):
    captions: list[CaptionItem]


def write_story(llm: LLM, s: Stats) -> dict:
    facts = digest(s)
    n = len(s.eras or [])
    ask = {
        "eras": f"exactly {n} names, one per era in order; 2-5 words each, evocative, may use the genre or an artist "
                "(e.g. 'The Shoegaze Winter', 'Peak Copper Lanterns')" if n else "an empty list",
        "book": "if this year were a novel: a short title (max 6 words, not just a song title) and a one-line subtitle",
        "sound_status": f"two short sentences explaining why their listening style is '{s.sound_status.title}'"
                        if s.sound_status else "an empty string",
    }
    user = f"Facts:\n{json.dumps(facts, ensure_ascii=False)}\n\nWrite JSON with keys:\n{json.dumps(ask, ensure_ascii=False)}"
    out = llm.chat_json(SYSTEM, user, StoryOut)
    if n and len(out.eras) != n:
        out.eras = []
    return {"eras": [e.strip().strip('"') for e in out.eras], "book": out.book.model_dump(),
            "sound_status": out.sound_status.strip()}


_NUM = re.compile(r"\d[\d,.]*")
# "more than 404 times" changes the fact; numbers must be stated as they are.
FUZZY = re.compile(r"\b(more than|over|almost|nearly|about|around|roughly|under|less than|at least|upwards of)\s+\d", re.I)


def _numbers(text: str) -> set[str]:
    out = set()
    for m in _NUM.findall(text):
        m = m.replace(",", "").rstrip(".")
        out.add(m.lstrip("0") or "0")
    return out


def names_only(facts: dict) -> dict:
    """The digest without numbers: context for captions, so the model isn't tempted to quote other figures."""
    if isinstance(facts, dict):
        return {k: names_only(v) for k, v in facts.items() if not isinstance(v, (int, float)) or isinstance(v, bool)}
    if isinstance(facts, list):
        return [names_only(v) for v in facts]
    return facts


class OneCaption(BaseModel):
    text: str = Field(max_length=200)


def write_captions(llm: LLM, s: Stats, templates: dict[str, str], story: dict | None = None,
                   progress=None) -> dict[str, str]:
    """templates: slide id -> template caption. Returns slide id -> LLM caption, only for lines that keep
    the template's numbers (and add none) and actually say something new. One request per slide: small
    local models rewrite far better that way than in one batch."""
    from rewind.ai.llm import LLMError

    if not templates:
        return {}
    # Flavour only (genres, habits, decade, era names); names of artists, songs and albums come from each
    # slide's own caption, so the model can't attach the wrong one to a fact.
    facts = names_only(digest(s))
    for k in ("eras", "top_tracks", "top_artists", "top_albums", "audio_twin"):
        facts.pop(k, None)
    known = _known_names(s)
    if story and story.get("eras"):
        facts["era_names"] = story["eras"]
    context = json.dumps(facts, ensure_ascii=False)
    year = str(s.meta.year or "")
    result: dict[str, str] = {}
    for i, (sid, plain) in enumerate(templates.items()):
        if progress:
            progress("captions", i, len(templates))
        allowed = _numbers(plain) | {year}
        nums = ", ".join(sorted(_numbers(plain))) or "none"
        user = (f"About the listener: {context}\n\nThis slide of their recap says: \"{plain}\"\n"
                "Rewrite it as one fresh narrator line in your own words (max 18 words): warm, a bit witty, concrete. "
                f"Keep its key fact. Numbers allowed: {nums} (exactly as written, no others, no 'more than'). "
                'Keep names exactly as written. Reply as {"text": "..."}')
        for attempt in range(2):
            try:
                text = " ".join(_strip_think(llm.chat_json(SYSTEM, user, OneCaption).text).split()).strip('"')
            except LLMError:
                break
            extra = _numbers(text) - allowed
            if FUZZY.search(text):
                extra = extra | {"a vague number"}
            names = {n for n in known if n.lower() in text.lower() and n.lower() not in plain.lower()}
            if text and not extra and not names and not _same(text, plain) and len(text.split()) <= 26:
                result[sid] = text
                break
            problem = (f"It used numbers that aren't allowed ({', '.join(sorted(extra))})." if extra
                       else f"It named {', '.join(sorted(names))}, which this slide isn't about." if names
                       else "Make it different and shorter.")
            user += f'\nYour last try was: "{text}". {problem}'
    return result


def _known_names(s: Stats) -> set[str]:
    """Artist, song and album names in the stats (3+ characters, to avoid matching ordinary words)."""
    names: set[str] = set()
    if s.tops:
        names |= {a.artist for a in s.tops.artists[:50]} | {t.track for t in s.tops.tracks[:50]} | {a.album for a in s.tops.albums[:30]}
    return {n for n in names if n and len(n) >= 3}


def _same(a: str, b: str) -> bool:
    norm = lambda t: re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()  # noqa: E731
    return norm(a) == norm(b)


def _strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
