"""habits: hour x weekday heatmap, chronotype, weekday vs weekend, longest session."""

from datetime import timedelta

from rewind.config.stats_schema import Habits, Session
from rewind.stats.context import Context

KEY = "habits"
REQUIRES = ("listens",)

NIGHT = {22, 23, 0, 1, 2, 3, 4}
MORNING = {5, 6, 7, 8, 9}


def compute(ctx: Context) -> Habits:
    ls = ctx.listens
    heat = [[0] * 24 for _ in range(7)]
    for x in ls:
        heat[x.local.weekday()][x.local.hour] += 1
    by_hour = [sum(heat[d][h] for d in range(7)) for h in range(24)]
    by_day = [sum(row) for row in heat]
    n = len(ls)
    night = sum(by_hour[h] for h in NIGHT) / n
    morning = sum(by_hour[h] for h in MORNING) / n
    peak_hour = max(range(24), key=lambda h: by_hour[h])
    if night >= 0.25:
        chrono = "night_owl"
    elif morning >= 0.25:
        chrono = "early_bird"
    else:
        chrono = "daytime" if 10 <= peak_hour < 18 else "evening"

    weekdays = weekends = 0
    d = ctx.start
    while d <= ctx.end:
        if d.weekday() < 5:
            weekdays += 1
        else:
            weekends += 1
        d += timedelta(days=1)

    # Sessions: a listen starts a new session if it begins more than `gap` after the previous ended.
    gap = timedelta(minutes=ctx.cfg.stats.session_gap_minutes)
    best = None
    s_start, s_end, s_n, s_ms = ls[0].local, ls[0].local + timedelta(milliseconds=ls[0].ms), 1, ls[0].ms
    for x in ls[1:]:
        if x.local - s_end > gap:
            if best is None or s_end - s_start > best[1] - best[0]:
                best = (s_start, s_end, s_n, s_ms)
            s_start, s_end, s_n, s_ms = x.local, x.local, 0, 0
        s_end = max(s_end, x.local + timedelta(milliseconds=x.ms))
        s_n += 1
        s_ms += x.ms
    if best is None or s_end - s_start > best[1] - best[0]:
        best = (s_start, s_end, s_n, s_ms)

    return Habits(
        heatmap=heat,
        peak_hour=peak_hour,
        peak_weekday=max(range(7), key=lambda i: by_day[i]),
        chronotype=chrono,
        night_share=round(night, 4),
        morning_share=round(morning, 4),
        weekday_avg_plays=round(sum(by_day[:5]) / max(1, weekdays), 2),
        weekend_avg_plays=round(sum(by_day[5:]) / max(1, weekends), 2),
        longest_session=Session(start=best[0], end=best[1], plays=best[2], minutes=round(best[3] / 60000, 1)),
    )
