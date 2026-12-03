"""mood/energy: play-weighted monthly energy, valence and tempo from the audio analysis (`rewind ai`)."""

from collections import Counter, defaultdict

from rewind.config.stats_schema import MoodEnergy, MoodMonth
from rewind.stats.context import Context

KEY = "mood_energy"
REQUIRES = ("listens", "audio_features")
MIN_COVERAGE = 0.25  # share of plays with features, year and month
MIN_PLAYS = 3  # for the most energetic / calmest track


def compute(ctx: Context) -> MoodEnergy | None:
    f = ctx.features
    have = [x for x in ctx.listens if x.track_key in f]
    if not ctx.listens or len(have) / len(ctx.listens) < MIN_COVERAGE:
        return None
    by_month = defaultdict(list)
    all_month = Counter(x.local.strftime("%Y-%m") for x in ctx.listens)
    for x in have:
        by_month[x.local.strftime("%Y-%m")].append(f[x.track_key])

    def avg(rows, i):
        return round(sum(r[i] for r in rows) / len(rows), 3)

    months = [MoodMonth(month=m, energy=avg(rows, 2), valence=avg(rows, 3), bpm=round(avg(rows, 1), 1),
                        coverage=round(len(rows) / all_month[m], 3))
              for m in ctx.months() if (rows := by_month.get(m)) and len(rows) / all_month[m] >= MIN_COVERAGE]
    if len(months) < 2:
        return None
    rows = [f[x.track_key] for x in have]
    plays = Counter(x.track_key for x in have)
    ms = defaultdict(int)
    for x in have:
        ms[x.track_key] += x.ms
    regulars = [k for k, n in plays.items() if n >= MIN_PLAYS] or list(plays)
    loud = max(regulars, key=lambda k: (f[k][2], plays[k]))
    calm = min(regulars, key=lambda k: (f[k][2], -plays[k]))
    engines = Counter(f[k][0] for k in plays)
    return MoodEnergy(
        engine=engines.most_common(1)[0][0],
        months=months,
        energy=avg(rows, 2), valence=avg(rows, 3), bpm=round(avg(rows, 1), 1),
        coverage=round(len(have) / len(ctx.listens), 3),
        peak_energy_month=max(months, key=lambda m: m.energy).month,
        calmest_month=min(months, key=lambda m: m.energy).month,
        happiest_month=max(months, key=lambda m: m.valence).month,
        most_energetic=ctx.track_ref(loud, plays[loud], ms[loud]),
        calmest=ctx.track_ref(calm, plays[calm], ms[calm]),
    )
