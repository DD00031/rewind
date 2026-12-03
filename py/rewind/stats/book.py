"""year as a book: a title and chapters (the eras). Template now; the LLM may rewrite it later."""

from rewind.config.stats_schema import Book
from rewind.stats.context import Context

KEY = "book"
REQUIRES = ("listens", "result:eras", "result:tops")


def compute(ctx: Context) -> Book:
    eras, tops = ctx.results["eras"], ctx.results["tops"]
    title = tops.tracks[0].track if tops.tracks else "Untitled"
    who = tops.artists[0].artist if tops.artists else "you"
    return Book(
        title=title,
        subtitle=f"A year in {len(eras)} chapters, with a foreword by {who}",
        chapters=[e.name for e in eras],
    )
