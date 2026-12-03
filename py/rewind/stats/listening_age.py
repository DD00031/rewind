"""listening age: median release year of your plays, turned into a Wrapped-style age."""

from collections import Counter

from rewind.config.stats_schema import DecadeShare, ListeningAge
from rewind.stats.context import Context

KEY = "listening_age"
REQUIRES = ("listens", "release_years")
FORMATIVE_AGE = 18  # people tend to keep loving the music they heard around this age


def compute(ctx: Context) -> ListeningAge | None:
    years = sorted(x.release_year for x in ctx.listens if x.release_year)
    if not years:
        return None
    median = years[len(years) // 2]
    decades = Counter(f"{y // 10 * 10}s" for y in years)
    ref_year = ctx.year or ctx.end.year
    return ListeningAge(
        weighted_release_year=float(median),
        age=max(FORMATIVE_AGE, ref_year - median + FORMATIVE_AGE),
        top_decade=decades.most_common(1)[0][0],
        decades=[DecadeShare(decade=d, plays=n, share=round(n / len(years), 4)) for d, n in sorted(decades.items())],
        coverage=round(len(years) / len(ctx.listens), 4),
    )
