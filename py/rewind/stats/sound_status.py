"""sound status: one of six fixed labels from loyalty, discovery and habits, with template text.
The LLM (milestone 7) may rewrite the text; the label itself is always rule-based."""

from rewind.config.stats_schema import SoundStatus
from rewind.stats.context import Context

KEY = "sound_status"
REQUIRES = ("listens", "result:loyalty", "result:habits", "result:totals")

TITLES = {
    "explorer": "The Explorer",
    "devotee": "The Devotee",
    "night_owl": "The Night Shift",
    "early_bird": "The Sunrise Set",
    "marathoner": "The Marathoner",
    "shapeshifter": "The Shapeshifter",
}


def compute(ctx: Context) -> SoundStatus:
    r = ctx.results
    loyalty, habits, totals, disc = r["loyalty"], r["habits"], r["totals"], r.get("discovery")
    session_h = habits.longest_session.minutes / 60 if habits.longest_session else 0
    scores = {
        "explorer": min(1.0, disc.new_artist_share_of_plays / 0.35) if disc and disc.reliable else 0.0,
        "devotee": min(1.0, loyalty.top5_artist_share / 0.45),
        "night_owl": min(1.0, habits.night_share / 0.3),
        "early_bird": min(1.0, habits.morning_share / 0.3),
        "marathoner": min(1.0, session_h / 6),
        "shapeshifter": min(1.0, (totals.unique_artists / max(1, totals.plays)) / 0.2),
    }
    status = max(scores, key=lambda k: (scores[k], k))
    top_share = f"{loyalty.top5_artist_share:.0%}"
    text = {
        "explorer": f"{disc.new_artist_share_of_plays:.0%} of your plays went to artists you'd never heard before." if disc else "",
        "devotee": f"Your top five artists took {top_share} of everything you played. You know who you love.",
        "night_owl": f"{habits.night_share:.0%} of your listening happened between 10pm and 5am.",
        "early_bird": f"{habits.morning_share:.0%} of your listening happened between 5 and 10 in the morning.",
        "marathoner": f"Your longest session ran {session_h:.1f} hours without a real break.",
        "shapeshifter": f"{totals.unique_artists:,} different artists. You don't stay in one place for long.",
    }[status]
    return SoundStatus(status=status, title=TITLES[status], text=text,
                       scores={k: round(v, 3) for k, v in scores.items()})
