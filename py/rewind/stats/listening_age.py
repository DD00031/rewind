"""listening age: needs release years from MusicBrainz enrichment (milestone 2)."""

from rewind.config.stats_schema import ListeningAge
from rewind.stats.context import Context

KEY = "listening_age"
REQUIRES = ("listens", "release_years")


def compute(ctx: Context) -> ListeningAge | None:
    return None  # implemented with enrichment
