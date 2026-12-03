"""eras: split the range into a few contiguous periods with a different sound.

Weeks are described by their genre mix (or artist mix without genres), plus coarse energy and mood
bands when audio analysis has run (`rewind ai`). Neighbouring periods are
merged, most similar first, until at most `MAX_ERAS` remain and none is shorter than `MIN_WEEKS`.
Names are templates ("Your Dream Pop Era"); the LLM (milestone 7) may rename them.
"""

import math
from collections import Counter
from datetime import timedelta

from rewind.config.stats_schema import Era
from rewind.stats.context import L, Context, aggregate, ranked

KEY = "eras"
REQUIRES = ("listens",)
MAX_ERAS = 5
MIN_WEEKS = 4
_ROMAN = ["I", "II", "III", "IV", "V"]


def _cos(a: Counter, b: Counter) -> float:
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _title(s: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in s.split())


def compute(ctx: Context) -> list[Era] | None:
    use_genre = "genres" in ctx.capabilities
    feat = (lambda x: x.genre) if use_genre else (lambda x: x.artist_key)
    n_weeks = (ctx.end - ctx.start).days // 7 + 1
    if n_weeks < MIN_WEEKS * 2:
        return None
    weeks: list[list[L]] = [[] for _ in range(n_weeks)]
    for x in ctx.listens:
        weeks[(x.day - ctx.start).days // 7].append(x)
    # Segments: [first_week, last_week, feature counter]
    def week_vector(w: list[L]) -> Counter:
        c = Counter(k for k in map(feat, w) if k)
        for x in w:  # "~" keys: audio bands, used for grouping but never for names
            f = ctx.features.get(x.track_key)
            if f:
                c[f"~e{min(3, int(f[2] * 4))}"] += 0.5
                c[f"~v{min(3, int(f[3] * 4))}"] += 0.5
        return c

    segs = [[i, i, week_vector(w)] for i, w in enumerate(weeks)]
    while len(segs) > 1:
        short = [i for i, s in enumerate(segs) if s[1] - s[0] + 1 < MIN_WEEKS]
        if len(segs) <= MAX_ERAS and not short:
            break
        best, best_score = 0, -1.0
        for i in range(len(segs) - 1):
            a, b = segs[i], segs[i + 1]
            score = _cos(a[2], b[2])
            if a[1] - a[0] + 1 < MIN_WEEKS or b[1] - b[0] + 1 < MIN_WEEKS:
                score += 1.0  # absorb short segments first
            if score > best_score:
                best, best_score = i, score
        a, b = segs[best], segs.pop(best + 1)
        a[1], a[2] = b[1], a[2] + b[2]

    overall = Counter(k for k in map(feat, ctx.listens) if k)
    total = sum(overall.values()) or 1
    artist_all = aggregate(ctx.listens, lambda x: x.artist_key)
    n_all = len(ctx.listens)
    seen: Counter = Counter()
    eras = []
    for first, last, counts in segs:
        ls = [x for w in weeks[first:last + 1] for x in w]
        if not ls:
            continue
        n = sum(counts.values()) or 1
        # The most *distinctive* feature names the era: a high share here, relative to the whole range.
        cands = sorted((k for k, c in counts.items() if c / n >= 0.08 and not k.startswith("~")),
                       key=lambda k: -(counts[k] / n) / (overall[k] / total) * math.sqrt(counts[k] / n))
        label_of = lambda k: _title(k) if use_genre else ctx.artist_ref(k, 0, 0).artist  # noqa: E731
        key = next((k for k in cands if label_of(k) not in seen), cands[0] if cands else None)
        label = label_of(key) if key else "Untitled"
        seen[label] += 1
        name = f"Your {label} Era" if use_genre else f"The {label} Era"
        if seen[label] > 1:
            name += f", Part {_ROMAN[min(seen[label], len(_ROMAN)) - 1]}"
        t = ranked(aggregate(ls, lambda x: x.track_key), 1)
        start = ctx.start + timedelta(weeks=first)
        end = min(ctx.end, ctx.start + timedelta(weeks=last + 1) - timedelta(days=1))
        genre = Counter(x.genre for x in ls if x.genre).most_common(1)
        here = aggregate(ls, lambda x: x.artist_key)
        lift = sorted(here, key=lambda k: -here[k][0] * (here[k][0] / len(ls)) / (artist_all[k][0] / n_all))
        eras.append(Era(
            name=name, start=start, end=end, plays=len(ls), genre=genre[0][0] if genre else None,
            artists=[ctx.artist_ref(k, 0, 0).artist for k in lift[:3]],
            track=ctx.track_ref(*t[0]) if t else None,
        ))
    return eras if len(eras) >= 2 else None


